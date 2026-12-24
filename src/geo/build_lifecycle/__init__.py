"""Event-sourced offline projections. Never writes the production lifecycle or weights."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID

from geo.domain.state_machines import (
    TRANSITIONS,
    TransitionEvidence,
    validate_transition,
)
from geo.domain.state_machines import StrategyLifecycle as S
from geo.strategies.dsl_validator import validate_definition
from geo.strategies.loader import NO_OP, canonical_strategy_id, load_seed

from .drift import monitor


def _check(flag, reason):
    if not flag:
        raise ValueError(reason)


def _time(value):
    t = datetime.fromisoformat(value) if isinstance(value, str) else value
    _check(isinstance(t, datetime) and t.utcoffset() is not None, "Timezone required")
    return t.astimezone(UTC)


def _now():
    return datetime.now(UTC).isoformat()


def _digest(value):
    return sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


def _profile(sid, name, version, operation_ids, status, created_at, scope):
    return {
        "strategy_id": sid,
        "name": name,
        "version": version,
        "operation_ids": operation_ids,
        "status": status.value,
        "created_at": created_at,
        "scope": scope,
        "approvals": [],
        "industries": [],
        "platforms": [],
        "article_types": [],
        "model_version": None,
        "platform_version": None,
        "feature_version": None,
        "evidence_level": None,
        "sample_size": 0,
        "last_experiment_at": None,
        "gains": [],
        "risks": [],
        "costs": [],
        "intervals": [],
        "failures": [],
        "experiments": [],
        "valid_from": None,
        "valid_until": None,
        "next_review_at": None,
        "approval_until": None,
        "consent_until": None,
        "evidence_until": None,
        "stale_days": None,
        "paused": False,
        "pause_reason": None,
        "recovery_conditions": [],
        "cooldown_until": None,
        "alerts": [],
        "tickets": [],
        "history": [],
        "versions": [],
        "detectors": {},
        "evidence_revoked": False,
        "fact_risk": False,
        "observation_hold": False,
        "available_scope": [],
        "eligible_experiments": [],
        "consumed": [],
        "dsl_valid": False,
        "production_enabled": False,
        "projection": "ISOLATED_RESEARCH",
    }


def profiles(scope="local", at=None):
    """Reproduce WP09 seed status. Creation time refers to the local projection."""
    seed = load_seed()
    timestamp = _time(at or _now()).isoformat()
    rows = []
    for sid, card in seed.cards.items():
        definition = card["definition"]
        row = _profile(
            sid,
            definition["name"],
            definition["version"],
            card["metadata"]["operation_ids"],
            S.S2_CANDIDATE_DSL,
            timestamp,
            scope,
        )
        row.update(
            article_types=[card["metadata"]["applicable_genres"]],
            dsl_valid=True,
            dsl_digest=_digest(definition),
            parameter_version=card["metadata"]["parameter_version"],
            research_grade=card["research_evidence"]["reported_grade"],
        )
        rows.append(row)
    return rows


def register(strategy_id, name, version, scope, at=None):
    _check(
        canonical_strategy_id(strategy_id).startswith("STR_DISC_")
        and name.strip()
        and scope.strip()
        and re.fullmatch(r"\d+\.\d+\.\d+", version),
        "Invalid research candidate",
    )
    return _profile(
        strategy_id,
        name,
        version,
        [],
        S.S0_LATENT_PATTERN,
        _time(at or _now()).isoformat(),
        scope,
    )


def _dsl(profile, event):
    definition = event["definition"]
    sid = profile["strategy_id"]
    _check(
        definition["strategy_id"] == sid
        and definition["version"] == profile["version"],
        "Wrong strategy version",
    )
    if sid.startswith("STR_CORE_"):
        seed = load_seed()
        ids = seed.cards[sid]["metadata"]["operation_ids"]
        validate_definition(definition, operation_ids=ids, operations=seed.operations)
    else:
        # Discovered IDs cannot own OP_* under WP09. Validate a shadow copy against
        # a single approved structural parent, retain original ID only in quarantine.
        from geo.strategies.dsl_validator import schema_validate

        schema_validate(definition)
        seed = load_seed()
        parent = event["compatible_parent"]
        _check(parent in seed.cards and parent != NO_OP, "Invalid parent")
        ids = event["operation_ids"]
        validate_definition(
            {**definition, "strategy_id": parent},
            operation_ids=ids,
            operations=seed.operations,
        )
        profile["compatible_parent"] = parent
    profile.update(
        dsl_valid=True, operation_ids=list(ids), dsl_digest=_digest(definition)
    )


def _ticket(p, reason, now, **details):
    if any(t["reason"] == reason and t["status"] == "open" for t in p["tickets"]):
        return
    key = _digest(
        [p["scope"], p["strategy_id"], p["version"], now, reason, len(p["tickets"])]
    )[:20]
    p["tickets"].append(
        {
            "ticket_id": key,
            "id": key,
            "reason": reason,
            "status": "open",
            "created_at": now,
            "details": details,
        }
    )


def _pause(p, reasons, t, days=7):
    if not p["paused"]:
        p["cooldown_until"] = (t + timedelta(days=days)).isoformat()
    p.update(
        paused=True,
        pause_reason=" / ".join(reasons),
        recovery_conditions=[
            "RISK_CLEARED",
            "COOLDOWN_ELAPSED",
            "REVERIFIED",
            "HUMAN_APPROVAL",
        ],
    )
    for r in reasons:
        _ticket(p, r, t.isoformat())


def _scan(p, event, t):
    reasons = []
    immediate = []
    if p["valid_from"] and _time(p["valid_from"]) > t:
        immediate.append("NOT_YET_VALID")
    for field, code in (
        ("valid_until", "TTL_EXPIRED"),
        ("consent_until", "CONSENT_EXPIRED"),
        ("approval_until", "APPROVAL_EXPIRED"),
        ("evidence_until", "STALE_EVIDENCE"),
    ):
        if p[field] and _time(p[field]) <= t:
            immediate.append(code)
    if p["next_review_at"] and _time(p["next_review_at"]) <= t:
        reasons.append("REVIEW_DUE")
    if not p["last_experiment_at"]:
        reasons.append("NEVER_VERIFIED")
    elif (
        p["stale_days"]
        and _time(p["last_experiment_at"]) + timedelta(days=p["stale_days"]) <= t
    ):
        reasons.append("LONG_UNVERIFIED")
    for field in ("platform_version", "model_version", "feature_version"):
        if p[field] and field in event and event[field] != p[field]:
            reasons.append(field.upper() + "_CHANGED")
    for field in ("fact_risk", "evidence_revoked"):
        if event.get(field) is True:
            p[field] = True
        if p[field]:
            immediate.append(field.upper())
    p["observation_hold"] = event.get("platform_unavailable", p["observation_hold"])
    if p["observation_hold"]:
        reasons.append("OBSERVATION_SUSPENDED")
    else:
        for key in (
            "error_rate_up",
            "industry_shift",
            "intent_shift",
            "distribution_shift",
        ):
            if event.get(key) is True:
                reasons.append(key.upper())
        gains = p["gains"]
        if (
            len(gains) >= 3
            and max(gains[-3:]) < 0
            and p["strategy_id"] not in ("STR_CORE_0016", "STR_CORE_0017", NO_OP)
        ):
            reasons.append("NEGATIVE_STREAK")
        if "reference" in event or "observed" in event:
            p["detectors"] = monitor(event["reference"], event["observed"])
            if any(
                row["first"] is not None and not row["recovered"]
                for row in p["detectors"].values()
            ):
                reasons.append("DRIFT_REVIEW")
    p["alerts"] = sorted(set(immediate + reasons))
    for reason in p["alerts"]:
        _ticket(p, reason, t.isoformat())
    if immediate:
        _pause(p, immediate, t)


def _trusted(p, e, t, resolve):
    """Only maintenance supplies an independent resolver. UI assertions have no authority."""
    _check(resolve is not None and e.get("approval_id"), "Trusted review required")
    approval = resolve(e["approval_id"])
    _check(
        isinstance(approval, dict)
        and approval.get("id") == e["approval_id"]
        and approval["id"] not in p["consumed"],
        "Consumed or invalid approval",
    )
    _check(
        all(
            approval.get(k) == p[k]
            for k in ("scope", "strategy_id", "version", "status")
        )
        and approval.get("event_hash") == event_hash(e)
        and approval.get("approver", "").strip()
        and approval["approver"] != e["actor"]
        and _time(approval["approved_at"]) <= t < _time(approval["expires_at"]),
        "Approval mismatch",
    )
    p["consumed"].append(approval["id"])
    p["approvals"].append(deepcopy(approval))
    return approval


def event_hash(event):
    return _digest({k: v for k, v in event.items() if k not in ("at", "approval_id")})


def _transition(p, e, approval):
    old, target = S(p["status"]), S(e["target"])
    refs = {k: UUID(v) for k, v in approval.get("evidence", {}).items()}
    _check(
        set(refs)
        <= TransitionEvidence.__annotations__.keys() - {"decision_id", "approval_id"},
        "Unexpected evidence",
    )
    validate_transition(
        old,
        target,
        TransitionEvidence(
            decision_id=UUID(approval["id"]), approval_id=UUID(approval["id"]), **refs
        ),
    )
    _check(p["strategy_id"] != NO_OP, "Protected identity")
    _check(
        target
        not in (
            S.S7_CONDITIONAL_CANARY,
            S.S8_PRODUCTION,
            S.S6_LIVE_RCT_L3,
            S.S5_SIM_RAG_L2,
        )
        or not p["paused"],
        "Risk pause in effect",
    )
    if target == S.S2_CANDIDATE_DSL:
        _dsl(p, e)
    if target not in (S.S1_HYPOTHESIS, S.S12_RETIRED_NEGATIVE):
        _check(p["dsl_valid"], "Missing validated DSL")
    if target in (
        S.S5_SIM_RAG_L2,
        S.S6_LIVE_RCT_L3,
        S.S7_CONDITIONAL_CANARY,
        S.S8_PRODUCTION,
    ):
        minimum = (
            2 if target == S.S5_SIM_RAG_L2 else (4 if target == S.S8_PRODUCTION else 3)
        )
        _check(
            approval.get("evidence_level") in [f"E{n}" for n in range(minimum, 5)],
            "Evidence grade insufficient",
        )
    if refs:
        _check(approval.get("project_verified") is True, "Unverified evidence")
    if target == S.S12_RETIRED_NEGATIVE:
        p["available_scope"] = []
    p.update(
        status=target.value,
        evidence_level=approval.get("evidence_level", p["evidence_level"])
        if refs
        else p["evidence_level"],
    )


def _observe(p, e, t):
    import math

    level = e["level"]
    _check(
        level in p["eligible_experiments"]
        and e["experiment_id"]
        and e["experiment_id"] not in p["experiments"],
        "Missing experiment eligibility or duplicate",
    )
    _check(
        e.get("settled") is True
        and _time(e["available_at"]) <= t
        and (
            not p["last_experiment_at"]
            or _time(e["available_at"]) >= _time(p["last_experiment_at"])
        ),
        "Pending or future experiment",
    )
    _check(
        type(e["n"]) is int
        and e["n"] > 0
        and not p["paused"]
        and not p["observation_hold"],
        "Observation unavailable",
    )
    gain, risk, cost = e["gain"], e["risk"], e["cost"]
    low, high = e["interval"]
    _check(
        all(
            type(x) in (int, float) and math.isfinite(x)
            for x in (gain, risk, cost, low, high)
        )
        and low <= high
        and 0 <= risk <= 1
        and cost >= 0,
        "Invalid experiment statistics",
    )
    p["sample_size"] += e["n"]
    p["last_experiment_at"] = e["available_at"]
    for field, value in (
        ("gains", gain),
        ("costs", cost),
        ("risks", risk),
        ("intervals", [low, high]),
        ("experiments", e["experiment_id"]),
    ):
        p[field].append(value)
    if e.get("failure"):
        p["failures"].append({"experiment": e["experiment_id"], "reason": e["failure"]})


def _policy(p, e):
    for k in (
        "valid_from",
        "valid_until",
        "next_review_at",
        "consent_until",
        "evidence_until",
        "approval_until",
    ):
        if k in e:
            p[k] = _time(e[k]).isoformat()
    if p["valid_from"] and p["valid_until"]:
        _check(_time(p["valid_from"]) < _time(p["valid_until"]), "Invalid TTL")
    if "stale_days" in e:
        _check(
            type(e["stale_days"]) is int and e["stale_days"] > 0, "Invalid evidence age"
        )
        p["stale_days"] = e["stale_days"]
    for k in ("platform_version", "model_version", "feature_version"):
        if k in e:
            _check(isinstance(e[k], str) and e[k].strip(), "Missing version")
            p[k] = e[k]
    for k in ("industries", "platforms", "article_types", "available_scope"):
        if k in e:
            _check(
                isinstance(e[k], list)
                and all(isinstance(x, str) and x.strip() for x in e[k]),
                "Invalid scope",
            )
            p[k] = e[k]


def _event(profile, event, resolve):
    p = deepcopy(profile)
    e = deepcopy(event)
    kind = e["type"]
    t = _time(e.get("at") or _now())
    now = t.isoformat()
    e["at"] = now
    _check(
        t >= _time(p["history"][-1]["at"] if p["history"] else p["created_at"]),
        "Out of order",
    )
    _check(
        all(e.get(k, p[k]) == p[k] for k in ("scope", "strategy_id", "version")),
        "Scope mismatch",
    )
    _check(
        p["projection"] == "ISOLATED_RESEARCH"
        and p["status"] != S.S12_RETIRED_NEGATIVE,
        "Terminal or untrusted projection",
    )
    actor = e.get("actor", "scheduler" if kind == "scan" else "")
    _check(isinstance(actor, str) and actor.strip(), "Actor required")
    if kind not in ("scan", "observe"):
        _check(e.get("reason", "").strip(), "Reason required")
    old = p["status"]
    auth = None
    if kind == "scan":
        if "error_counts" in e:
            counts = e["error_counts"]
            _check(
                len(counts) == 2
                and all(
                    type(err) is int and type(n) is int and 0 <= err <= n and n > 0
                    for err, n in counts
                ),
                "Invalid counts",
            )
            (a, b), (c, d) = counts
            pooled = (a + c) / (b + d)
            if c / d - a / b > 1.96 * (pooled * (1 - pooled) * (1 / b + 1 / d)) ** 0.5:
                e["error_rate_up"] = True
        _scan(p, e, t)
    elif kind == "pause":
        _pause(p, [e["reason"]], t)
    elif kind == "review":
        ticket = next(
            (
                ticket
                for ticket in p["tickets"]
                if ticket["id"] == e["ticket_id"] and ticket["status"] == "open"
            ),
            None,
        )
        _check(ticket and e["decision"] in ("accept", "reject"), "Invalid review")
        ticket.update(
            status=e["decision"], reviewer=actor, reviewed_at=now, comment=e["reason"]
        )
    elif kind == "request":
        _check(S(e["target"]) in TRANSITIONS[S(old)], "Invalid transition")
        _ticket(
            p, "TRANSITION_" + e["target"], now, requested_by=actor, comment=e["reason"]
        )
    elif kind == "observe":
        _scan(p, {}, t)
        _observe(p, e, t)
    elif kind == "narrow":
        _check(
            isinstance(e["available_scope"], list)
            and set(e["available_scope"]) < set(p["available_scope"]),
            "Scope expansion forbidden",
        )
        p["available_scope"] = e["available_scope"]
    else:
        auth = _trusted(p, e, t, resolve)
        if kind == "transition":
            _scan(p, {}, t)
            _transition(p, e, auth)
        elif kind == "policy":
            _policy(p, e)
            _scan(p, {}, t)
        elif kind == "qualify":
            required = {
                "L1": S.S3_NOVELTY_AUDIT,
                "L2": S.S4_OFFLINE_L1,
                "L3": S.S5_SIM_RAG_L2,
                "CANARY": S.S7_CONDITIONAL_CANARY,
            }
            _scan(p, {}, t)
            _check(
                not p["paused"]
                and required.get(e["level"]) == old
                and e["level"] not in p["eligible_experiments"],
                "Ineligible experiment",
            )
            p["eligible_experiments"].append(e["level"])
        elif kind == "resume":
            _check(
                p["paused"]
                and _time(p["cooldown_until"]) <= t
                and auth.get("reverified") is True
                and auth.get("project_verified") is True,
                "Cooldown or reverification required",
            )
            p.update(
                fact_risk=False,
                evidence_revoked=False,
                paused=False,
                pause_reason=None,
                cooldown_until=None,
                recovery_conditions=[],
            )
            _scan(p, {}, t)
            _check(not p["paused"], "Risk remains")
        elif kind == "revise":
            version = e["new_version"]
            _check(
                re.fullmatch(r"\d+\.\d+\.\d+", version)
                and tuple(map(int, version.split(".")))
                > tuple(map(int, p["version"].split("."))),
                "Version must increase",
            )
            renewed = _profile(
                p["strategy_id"],
                p["name"],
                version,
                [],
                S.S0_LATENT_PATTERN,
                now,
                p["scope"],
            )
            renewed["versions"] = p["versions"] + [
                {k: v for k, v in p.items() if k not in ("history", "versions")}
            ]
            renewed.update(history=p["history"], consumed=p["consumed"])
            p = renewed
        else:
            raise ValueError("Unknown event")
    row = {
        "type": kind,
        "at": now,
        "actor": actor,
        "from": old,
        "to": p["status"],
        "event": e,
        "approval": auth,
        "previous": p["history"][-1]["digest"] if p["history"] else _digest(profile),
    }
    row["digest"] = _digest(row)
    p["history"].append(deepcopy(row))
    return p


def apply_event(profile: dict, event: dict, *, resolve=None) -> dict:
    try:
        return _event(profile, event, resolve)
    except (KeyError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("Invalid lifecycle payload") from exc


def replay(initial, history, until=None):
    p = deepcopy(initial)
    for row in history:
        if until and _time(row["at"]) > _time(until):
            break
        p = apply_event(p, row["event"], resolve=lambda _, r=row: r["approval"])
        _check(p["history"][-1] == row, "Audit mismatch")
    return p


def schedule(store, space, at, period_seconds=3600):
    """Use studio idempotency to enqueue at most one scoped scan per time bucket."""
    _check(
        space and type(period_seconds) is int and period_seconds >= 1, "Invalid cadence"
    )
    bucket = int(_time(at).timestamp()) // period_seconds
    return store.enqueue(
        space, "lifecycle", {}, f"lifecycle/{period_seconds}/{bucket}", priority=1
    )


def scan_space(store, space, at=None):
    """Refresh current, persisted projections. Concurrent writes fail on stale base revision."""
    records = {row["name"]: row for row in store.read(space, "profile")}
    timestamp = _time(at or _now()).isoformat()
    outputs = []
    for seed in profiles(scope=space, at=timestamp):
        key = seed["strategy_id"]
        prior = records.get(key, {"revision": 0, "body": seed})
        if prior["body"]["status"] == S.S12_RETIRED_NEGATIVE:
            continue
        row = apply_event(
            prior["body"], {"type": "scan", "scope": space, "at": timestamp}
        )
        store.save(space, "profile", key, row, base=prior["revision"])
        outputs.append(row)
    return outputs
