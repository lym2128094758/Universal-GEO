"""Versioned, shadow-only comparison on one recommendation pool."""

import math
import os
import random
from hashlib import sha256
from statistics import mean

from geo.build_strategy import fingerprint
from geo.studio import v4_reward

VERSION = "bt2-rank-1"
SEED = 74021
SHORT = frozenset({"E06", "A3", "fixed", "short"})
ABLATIONS = {
    "OPERATION": (
        "short",
        "joint",
        "is_qa",
        "is_lead",
        "is_bind",
        "is_original",
        "short_by_length",
        "short_by_rank",
    ),
    "LENGTH": ("length", "short_by_length"),
    "EDITION_SIZE": (
        "paragraphs",
        "sentences",
        "growth",
        "extra_blocks",
    ),
    "QUERY_MATCH": ("query_length", "overlap", "first_position", "short_by_rank"),
    "RETRIEVAL_PROXY": ("visible_mean", "visible_min"),
    "HISTORICAL_REWARD": (),
}


def pool(preview):
    """Retain qualified rows. Keep the first qualifying instance per exact text."""
    candidates = preview["candidates"]
    if not candidates or candidates[0]["id"] != "noop":
        raise ValueError("source fallback required")
    if len({r["id"] for r in candidates}) != len(candidates):
        raise ValueError("duplicate candidate identity")
    original = preview["original"]
    baseline = candidates[0]
    if baseline["text"] != original or baseline["operation"] not in {"noop", "A0"}:
        raise ValueError("invalid source fallback")
    if baseline["eligible"] is not True:
        return [baseline]
    binding = fingerprint(original)
    seen = {original}
    result = [baseline]
    for row in candidates[1:]:
        q = row["qualification"]
        body = row["text"]
        if (
            row["eligible"] is True
            and q["recommend"] is True
            and q.get("level", 0) >= 3
            and row["wp13"] is True
            and row["gate"] == "PASS"
            and row["proof"]["state"] == "AUTO_PASS"
            and q.get("source_sha256", binding) == binding
            and q.get("candidate_sha256", fingerprint(body)) == fingerprint(body)
            and body not in seen
        ):
            if row["operation"] in {"noop", "A0"}:
                raise ValueError("edit misclassified as source")
            if not math.isfinite(row["cost"]) or row["cost"] < 0:
                raise ValueError("invalid cost")
            seen.add(body)
            result.append(row)
    return result


def _model(path, digest):
    try:
        return v4_reward.read_model(
            path if path is not None else os.environ.get("GEO_V4_REWARD_PATH"),
            digest if digest is not None else os.environ.get("GEO_V4_REWARD_SHA256"),
        ), None
    except (ValueError, TypeError, OSError, RecursionError) as exc:
        reason = str(exc)
        return None, reason if reason in {
            "MISSING",
            "UNAVAILABLE",
            "DIGEST",
            "SCHEMA",
            "INVALID_WEIGHTS",
        } else "UNAVAILABLE"


def _random(seed, family, name):
    material = f"{VERSION}:{seed}:{family}:{name}".encode()
    return random.Random(int.from_bytes(sha256(material).digest(), "big"))


def _b8(base, rows):
    def valid(row):
        scores = row["scores"]
        deltas = [
            mean(
                after["engines"][i]["score"] - before["engines"][i]["score"]
                for after, before in zip(row["search"], base["search"], strict=True)
            )
            for i in (0, 1)
        ]
        return min(scores) >= 0 and min(deltas) >= -0.01

    return max(
        (r for r in rows if valid(r)),
        key=lambda r: (mean(r["scores"]), min(r["scores"]), -r["cost"]),
        default=base,
    )["id"]


def select(
    preview,
    *,
    family_id,
    seed=SEED,
    path=None,
    digest=None,
    operation_map=None,
    ablations=False,
):
    """Choose from server-built candidates with no access to evaluation outcomes.

    operation_map names explicitly audited feature equivalences. New components
    without one remain out of the old scorer's domain.
    """
    rows = pool(preview)
    base = rows[0]
    original = preview["original"]
    questions = preview["questions"]
    by_id = {row["id"]: row for row in rows}
    aliases = dict(operation_map or {})
    for a, b in aliases.items():
        if a in v4_reward.FAMILIES or b not in v4_reward.FAMILIES or b == "A0":
            raise ValueError("operation map changes a frozen category")
    model, model_error = _model(path, digest)
    original_x = None
    if model is not None:
        try:
            original_x = v4_reward.vector(original, questions, original, "A0")
        except ValueError:
            model_error = "UNSUPPORTED"

    def vector_score(row, op):
        if original_x is None or op not in v4_reward.FAMILIES:
            return {
                "state": "ABSTAIN",
                "reason": model_error or "UNSUPPORTED",
                "operation": op,
                "rank": None,
                "expected_gain": None,
            }, None
        if row is base:
            return {
                "state": "SHADOW",
                "operation": op,
                "rank": 0.0,
                "expected_gain": 0.0,
            }, original_x
        x = v4_reward.vector(original, questions, row["text"], op)
        result = v4_reward.estimate(model, x)
        result["rank"] -= v4_reward.estimate(model, original_x)["rank"]
        return {"state": "SHADOW", "operation": op, **result}, x

    old = {}
    predictions = {}
    features = {}
    for row in rows:
        key = row["id"]
        op = "A0" if row is base else row["operation"]
        old[key], x = vector_score(row, op)
        if op in aliases:
            predictions[key], x = vector_score(row, aliases[op])
        else:
            predictions[key] = old[key]
        if x is not None:
            features[key] = x

    short = [
        r for r in rows[1:] if aliases.get(r["operation"], r["operation"]) in SHORT
    ]
    supported = [k for k in by_id if predictions[k]["state"] == "SHADOW"]
    old_supported = [k for k in by_id if old[k]["state"] == "SHADOW"]
    short_support = ["noop"] + [r["id"] for r in short if r["id"] in supported]

    def rank_best(domain, scores):
        return max(domain, key=lambda k: (scores[k], -by_id[k]["cost"]), default="noop")

    ranks = {k: predictions[k]["rank"] for k in supported}
    original_ranks = {k: old[k]["rank"] for k in old_supported}
    short_by_cost = sorted(short, key=lambda r: (r["cost"], r["id"]))
    short_by_id = sorted(short, key=lambda r: r["id"])
    draws = _random(seed, family_id, "eligible")
    shuffled = ranks.copy()
    edited = [k for k in supported if k != "noop"]
    values = [ranks[k] for k in edited]
    _random(seed, family_id, "model-predictions").shuffle(values)
    shuffled.update(zip(edited, values, strict=True))
    b8 = _b8(base, rows) if base["eligible"] else "noop"
    choices = {
        "NO_OP": "noop",
        "B9_ORIGINAL": rank_best(old_supported, original_ranks),
        "B9_FIXED": rank_best(supported, ranks),
        "E06_ALWAYS": short_by_id[0]["id"] if short else "noop",
        "E06_RANDOM": (
            _random(seed, family_id, "short").choice(short_by_id)["id"]
            if short
            else "noop"
        ),
        "E06_FIRST": short[0]["id"] if short else "noop",
        "E06_LOW_COST": short_by_cost[0]["id"] if short else "noop",
        "E06_RULE": max(
            short,
            key=lambda r: (min(r["scores"]), mean(r["scores"]), -r["cost"]),
            default=base,
        )["id"],
        "B8_ORIGINAL": b8,
        "B8_FIXED": b8,
        "RANDOM_ELIGIBLE": draws.choice(sorted(by_id)),
        "B9_SHUFFLED": rank_best(supported, shuffled),
        "B9_ZERO": rank_best(supported, dict.fromkeys(supported, 0.0)),
        "B9_SHORT_ONLY": rank_best([k for k in short_support if k in supported], ranks),
        "B9_EXPECTED_GAIN": rank_best(
            supported, {k: predictions[k]["expected_gain"] for k in supported}
        ),
    }
    if ablations:
        reordered = supported.copy()
        _random(seed, family_id, "candidate-order").shuffle(reordered)
        choices["B9_ORDER_SHUFFLED"] = rank_best(reordered, ranks)
        reordered_short = short.copy()
        _random(seed, family_id, "candidate-order").shuffle(reordered_short)
        choices["E06_FIRST_ORDER_SHUFFLED"] = (
            reordered_short[0]["id"] if reordered_short else "noop"
        )
        for name, fields in ABLATIONS.items():
            removed = [i for i, col in enumerate(v4_reward.COLUMNS) if col in fields]
            # Contributions to the difference of logits. Subtract on both
            # candidate and source sides; means and intercept cancel.
            masked = {
                k: ranks[k]
                - sum(
                    (features[k][i] - original_x[i])
                    * model["rank"][i]
                    / model["scale"][i]
                    for i in removed
                )
                for k in supported
            }
            choices["B9_WITHOUT_" + name] = rank_best(supported, masked)
    assert set(choices.values()) <= by_id.keys()
    return choices, {
        "version": VERSION,
        "seed": seed,
        "eligible": list(by_id),
        "short": [r["id"] for r in short],
        "supported_original": old_supported,
        "supported_fixed": supported,
        "predictions": predictions,
        "authorized_for_save": False,
    }


def oracle(eligible, measured):
    """Observed upper bound for one outcome position, with explicit missingness."""
    available = [k for k in eligible if measured.get(k) is not None]
    return {
        "eligible": len(eligible),
        "measured": len(available),
        "best": max((measured[k] for k in available), default=None),
    }
