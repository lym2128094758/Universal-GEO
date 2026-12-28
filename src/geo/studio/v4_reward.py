"""Portable, numeric-only shadow Hurdle and ranking inference. No save authority."""

import hashlib
import json
import math
import os
import re
from pathlib import Path
from statistics import mean

from geo.build_lab.mvp_engine import profile, proxy, retrieve
from geo.studio.engine_shadow import FEATURES, features

VERSION = "geo-v4-hurdle-1"
COLUMNS = [
    *FEATURES,
    "is_qa",
    "is_lead",
    "is_bind",
    "is_original",
    "visible_mean",
    "visible_min",
]
FAMILIES = {
    "E06": "QA",
    "A3": "QA",
    "fixed": "QA",
    "short": "QA",
    "qa": "QA",
    "faq": "QA",
    "long_qa": "QA",
    "lead": "LEAD",
    "bind_block": "BIND",
    "A0": "ORIGINAL",
}
TERMS = ("change", "positive", "large_up", "large_down", "rank")


def vector(original, questions, candidate, operation):
    if (
        operation not in FAMILIES
        or not isinstance(questions, (list, tuple))
        or len(questions) < 2
        or not all(
            isinstance(x, str) and x.strip()
            for x in (original, candidate, *questions[:2])
        )
    ):
        raise ValueError("UNSUPPORTED")
    qs = questions[:2]
    kind = FAMILIES[operation]
    chunks = [
        p[i : i + 450]
        for p in (x.strip() for x in re.split(r"\n\s*\n", candidate))
        for i in range(0, len(p), 450)
    ]
    docs = {f"T{i:04}": v for i, v in enumerate(chunks) if v.strip()}
    vals = [
        proxy(q, retrieve(profile(engine, budget=budget), q, docs))
        for q in qs
        for engine, budget in (("GE-01", 120), ("GE-02", 256))
    ]
    method = "A3" if operation in ("A3", "E06", "fixed", "short") else "A6"
    return [
        *features(original, qs, candidate, method),
        *[int(kind == x) for x in ("QA", "LEAD", "BIND", "ORIGINAL")],
        mean(vals),
        min(vals),
    ]


def _numeric(v, n):
    return (
        isinstance(v, list)
        and len(v) == n
        and all(
            type(x) in (float, int) and math.isfinite(x) and abs(x) < 1e8 for x in v
        )
    )


def read_model(path, digest):
    if not path or not digest:
        raise ValueError("MISSING")
    f = Path(path)
    if f.parent.joinpath("REVOKED").exists() or f.stat().st_size > 50000:
        raise ValueError("UNAVAILABLE")
    raw = f.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("DIGEST")
    m = json.loads(raw)
    if (
        not isinstance(m, dict)
        or m.get("state") != "SHADOW"
        or m.get("version") != VERSION
        or m.get("features") != COLUMNS
    ):
        raise ValueError("SCHEMA")
    n = len(COLUMNS)
    if (
        not all(_numeric(m.get(k), n) for k in ("mean", "scale"))
        or min(m["scale"]) < 1e-9
        or not all(_numeric(m.get(k), n + 1) for k in TERMS)
    ):
        raise ValueError("INVALID_WEIGHTS")
    return m


def estimate(model, x):
    if not _numeric(x, len(COLUMNS)):
        raise ValueError("FEATURES")
    z = [
        (v - a) / b for v, a, b in zip(x, model["mean"], model["scale"], strict=True)
    ] + [1.0]

    def linear(name):
        return sum(v * w for v, w in zip(z, model[name], strict=True))

    def prob(name):
        return 1 / (1 + math.exp(-max(-40, min(40, linear(name)))))

    c, p, u, d = [prob(k) for k in TERMS[:4]]
    gain = c * (p * (0.5 + 0.5 * u) - (1 - p) * (0.5 + 0.5 * d))
    second = c * (0.25 + 0.75 * (p * u + (1 - p) * d))
    return {
        "expected_gain": gain,
        "p_change": c,
        "p_positive_given_change": p,
        "uncertainty": math.sqrt(max(0.0, second - gain * gain)),
        "rank": linear("rank"),
    }


def predict(original, questions, candidate, operation, *, path=None, digest=None):
    """Return shadow gain over A0, standard deviation and a BT logit relative to A0."""
    result = {
        "state": "ABSTAIN",
        "shadow": True,
        "authorized_for_save": False,
        "expected_gain": None,
        "p_change": None,
        "uncertainty": None,
        "rank": None,
        "p_positive_given_change": None,
    }
    try:
        m = read_model(
            path if path is not None else os.environ.get("GEO_V4_REWARD_PATH"),
            digest if digest is not None else os.environ.get("GEO_V4_REWARD_SHA256"),
        )
        if operation == "A0" and candidate != original:
            raise ValueError("CHANGED_ORIGINAL")
        z = estimate(m, vector(original, questions, candidate, operation))
        if candidate == original:
            z = {**dict.fromkeys(z, 0.0), "p_positive_given_change": None}
        else:
            z["rank"] -= estimate(m, vector(original, questions, original, "A0"))[
                "rank"
            ]
        return result | z | {"state": "SHADOW", "version": VERSION}
    except (ValueError, TypeError, OverflowError, OSError, RecursionError) as exc:
        return result | {
            "reason": str(exc)
            if isinstance(exc, ValueError)
            and str(exc)
            in {
                "SCHEMA",
                "UNSUPPORTED",
                "INVALID_WEIGHTS",
                "MISSING",
                "UNAVAILABLE",
                "DIGEST",
                "CHANGED_ORIGINAL",
            }
            else "UNAVAILABLE"
        }
