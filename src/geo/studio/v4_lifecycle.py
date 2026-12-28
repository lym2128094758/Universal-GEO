"""Scope-specific research decisions. No write access to production strategies or models."""

import math
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime
from statistics import mean

from geo.domain.state_machines import StrategyLifecycle as State
from geo.domain.state_machines import TransitionEvidence, validate_transition
from geo.strategies.lifecycle import StrategyPolicy, freshness
from geo.studio.engine_v4_review import VERSION, digest


@dataclass(frozen=True)
class Scope:
    operation: str
    strategy_version: str
    parameter_version: str
    model_version: str
    platform: str
    algorithm: str
    industry: str
    article_type: str

    def __post_init__(self):
        if any(not isinstance(x, str) or not x.strip() for x in asdict(self).values()):
            raise ValueError("incomplete scope")

    @property
    def key(self):
        return digest(asdict(self))


def review_event(result, review, *, at):
    """Record a review of exactly the selected preview. Never credit an adoption."""
    if at.utcoffset() is None:
        raise ValueError("timezone")
    matches = [c for c in result["candidates"] if c["id"] == result["selected_id"]]
    if len(matches) != 1 or result["authorized_for_save"] is not False:
        raise ValueError("preview")
    row = matches[0]
    identity = digest([result["original"], row["text"], result["questions"]])
    if (
        review["binding"] != identity
        or review["version"] != VERSION
        or not row["eligible"]
        or review["machine_only"] is not True
        or review["approval"] is not False
        or review["authorized_for_save"] is not False
        or review["roles"]["E"]["status"] != review["status"]
    ):
        raise ValueError("review binding")
    return {
        "id": digest([identity, row["id"], review["version"], review["status"]]),
        "at": at.isoformat(),
        "operation": row["id"],
        "binding": identity,
        "review_version": VERSION,
        "status": review["status"],
        "proxy": mean(row["scores"]),
        "observed_gain": None,
        "training": False,
        "automatic_promotion": False,
        "authorized_for_save": False,
    }


def drift(gains):
    """One-sided negative CUSUM, EWMA and persistent losses on ordered observations."""
    ewma = cusum = 0.0
    alert = False
    streak = 0
    for x in gains:
        if type(x) not in (float, int) or not math.isfinite(x) or abs(x) > 1:
            raise ValueError("gain")
        ewma = 0.25 * x + 0.75 * ewma
        cusum = max(0, cusum - x - 0.03)
        streak = streak + 1 if x < 0 else 0
        alert = alert or cusum >= 1 or ewma <= -0.2 or streak >= 6
    return {"ewma": ewma, "cusum": cusum, "negative_run": streak, "alarm": alert}


def monitor(
    scope,
    requested,
    policy: StrategyPolicy,
    at,
    observations,
    *,
    revoked=(),
    paused=False,
):
    """Rebuild this scope from dated receipts, with current consent and evidence limits."""
    flags = list(freshness(policy, at, requested.model_version))
    for key, v in asdict(scope).items():
        if getattr(requested, key) != v:
            flags.append(key.upper() + "_CHANGED")
    if paused:
        flags.append("PAUSED")
    if scope.key in revoked:
        flags.append("CONSENT_REVOKED")
    seen = {}
    for r in observations:
        if r["scope"] != scope.key:
            continue
        stamp = datetime.fromisoformat(r["at"])
        expires = datetime.fromisoformat(r["expires"])
        if stamp.utcoffset() is None or expires.utcoffset() is None or expires <= stamp:
            raise ValueError("invalid evidence window")
        if (
            not policy.valid_from <= stamp <= at < expires
            or r["id"] in revoked
            or scope.key in revoked
        ):
            continue
        if (
            policy.evidence_window_seconds
            and (at - stamp).total_seconds() > policy.evidence_window_seconds
        ):
            continue
        if (
            r.get("kind") != "paired_outcome"
            or r.get("gain") is None
            or r.get("training") is False
        ):
            continue
        if seen.setdefault(r["id"], r) != r:
            raise ValueError("contradictory receipt")
    valid = sorted(
        seen.values(), key=lambda x: (datetime.fromisoformat(x["at"]), x["id"])
    )
    stats = drift([r["gain"] for r in valid])
    if stats["alarm"]:
        flags.append("EFFECT_DECAY")
    if len(valid) < 3:
        flags.append("COLD_START")
    return {
        "key": scope.key,
        "events": len(valid),
        "retained_ids": [r["id"] for r in valid],
        "reasons": flags,
        "status": "HOLD" if flags else "SHADOW",
        "automatic_promotion": False,
        **stats,
    }


def decide(preview, scope, decision):
    """A lifecycle gate may veto the chosen option. It cannot add another edit."""
    if decision["key"] != scope.key or scope.operation != preview["selected_id"]:
        raise ValueError("wrong scope")
    row = next(r for r in preview["candidates"] if r["id"] == scope.operation)
    ok = (
        decision["status"] == "SHADOW"
        and not decision["reasons"]
        and row["eligible"]
        and not preview["blocked"]
        and min(row["scores"]) >= 0
    )
    return {
        "id": scope.operation if ok else "noop",
        "authorized_for_save": False,
        "status": "SHADOW" if ok else "HOLD",
    }


def transition(current, target, proof: TransitionEvidence, *, verify=None):
    """Require an independent project evidence resolver, never trust user-supplied flags."""
    target = validate_transition(current, target, proof)
    if target in {
        State.S4_OFFLINE_L1,
        State.S5_SIM_RAG_L2,
        State.S6_LIVE_RCT_L3,
        State.S7_CONDITIONAL_CANARY,
        State.S8_PRODUCTION,
    } and (verify is None or verify(current, target, proof) is not True):
        raise PermissionError("verified human or experiment evidence required")
    return target


def discover(rows, existing=()):
    """Propose conditional rules only where distinct training families support them."""
    bins = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["split"] != "train":
            raise ValueError("non-training row")
        if r["arm"] != "A0" and r["y"] is not None:
            bins[r["operation"], r["topic"]][r["family"]].append(r["y"])
    proposals = []
    known = set(existing)
    for (op, topic), g in sorted(bins.items()):
        if len(g) < 3:
            continue
        vals = [mean(y) for y in g.values()]
        n = sum(x > 0 for x in vals)
        if n < 2 or mean(vals) <= 0:
            continue
        identity = digest([op, topic])
        status = (
            "DUPLICATE"
            if identity in known
            else "CONFLICT"
            if min(vals) < 0
            else "REVIEW"
        )
        proposals.append(
            {
                "key": identity,
                "operation": op,
                "topic": topic,
                "families": len(g),
                "positive": n,
                "negative": sum(x < 0 for x in vals),
                "mean_gain": mean(vals),
                "status": status,
                "state": State.S3_NOVELTY_AUDIT.value,
                "automatic_promotion": False,
            }
        )
    return proposals
