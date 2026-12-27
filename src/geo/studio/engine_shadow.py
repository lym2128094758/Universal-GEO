"""Numeric-only offline M04/M05 scoring. Advisory, never a save authority."""

import hashlib
import json
import math
import os
import re
import time
from pathlib import Path

FEATURES = (
    "short",
    "joint",
    "length",
    "paragraphs",
    "sentences",
    "digits",
    "limits",
    "query_length",
    "overlap",
    "growth",
    "extra_blocks",
    "first_position",
    "short_by_length",
    "short_by_rank",
)
VERSION = "geo-article-pair-v1"


def pairs(t):
    return {t[i : i + 2] for i in range(len(t) - 1)}


def features(text, questions, body, arm):
    if arm not in ("A3", "A6") or not text or len(questions) < 2 or not body:
        raise ValueError("unsupported example")
    q = questions[0]
    src = pairs(text)
    words = pairs(q)
    positions = [text.find(z) for z in words & src]
    position = min(positions, default=len(text)) / len(text)
    short = float(arm == "A3")
    return [
        short,
        1 - short,
        len(text) / 1000,
        (text.count("\n\n") + 1) / 10,
        text.count("。") / 30,
        len(re.findall(r"\d+", text)) / 30,
        len(re.findall(r"但|在|不|未|若|只有|限制|例外|除外|僅", text)) / 50,
        sum(len(v) for v in questions[:2]) / 100,
        len(words & src) / max(1, len(words)),
        (len(body) - len(text)) / len(text),
        (body.count("\n\n") - text.count("\n\n")) / 5,
        position,
        short * len(text) / 1000,
        short * position,
    ]


def load(path, digest):
    if not path or not digest:
        raise ValueError("MODEL_MISSING")
    file = Path(path)
    if file.stat().st_size > 500000:
        raise ValueError("SIZE")
    raw = file.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("DIGEST")
    model = json.loads(raw)
    if (
        model["version"] != VERSION
        or model["features"] != list(FEATURES)
        or model["state"] != "SHADOW"
    ):
        raise ValueError("VERSION")
    if (file.parent / "REVOKED").exists():
        raise ValueError("REVOKED")
    for k in ("ridge", "rank", "scale", "mean", "lower", "upper"):
        if len(model[k]) != len(FEATURES) or not all(
            type(x) in (float, int) and math.isfinite(x) for x in model[k]
        ):
            raise ValueError("SCHEMA")
    if not all(x > 0 for x in model["scale"]):
        raise ValueError("SCALE")
    return model


def predict(model, x, strict=True):
    if len(x) != len(FEATURES) or not all(math.isfinite(a) for a in x):
        raise ValueError("MISSING")
    if strict and any(
        not lo - s <= z <= hi + s
        for lo, hi, z, s in zip(
            model["lower"], model["upper"], x, model["scale"], strict=True
        )
    ):
        raise ValueError("OUT_OF_RANGE")
    v = [(z - a) / s for z, a, s in zip(x, model["mean"], model["scale"], strict=True)]

    def dot(u, w):
        return sum(a * b for a, b in zip(u, w, strict=True))

    gain = max(-1, min(1, model["bias"] + dot(v, model["ridge"])))
    rank = dot([a / b for a, b in zip(x, model["scale"], strict=True)], model["rank"])
    if not math.isfinite(rank):
        raise ValueError("invalid")
    return gain, rank


def advise(source, qs, options, *, timeout=0.25):
    start = time.monotonic()
    result = {
        "official": "NO_OP",
        "suggestion": "NO_OP",
        "baseline": "NO_OP",
        "training": False,
        "rows": [],
        "state": "FALLBACK",
    }
    try:
        model = load(os.getenv("GEO_SHADOW_MODEL"), os.getenv("GEO_SHADOW_SHA256"))
        result.update(
            state="SHADOW", snapshot=model["snapshot"], uncertainty=model["mae"]
        )
        best = 0.0
        for i, v in enumerate(options):
            if (
                v["method"] not in ("短答", "联合问答", "A3", "A6")
                or v["text"] == source
            ):
                result["rows"].append(
                    {
                        "index": i,
                        "reason": "NO_OP"
                        if v["text"] == source
                        else "NO_TRAINING_SUPPORT",
                    }
                )
                continue
            arm = "A3" if v["method"] in ("短答", "A3") else "A6"
            x = features(source, qs, v["text"], arm)
            gain, rank = predict(model, x)
            eligible = (
                v["status"] == "PASS"
                and v["wp13"] == "PASS"
                and bool(v["queries"])
                and min(z["delta"] for z in v["queries"]) >= 0
            )
            score = gain - model["mae"] - 0.02 * abs(x[9])
            result["rows"].append(
                {
                    "index": i,
                    "gain": gain,
                    "rank": rank,
                    "eligible": eligible,
                    "reason": "RESEARCH_ONLY" if eligible else "REVIEW_OR_LOSS",
                }
            )
            if eligible and rank > 0 and score > best:
                result["suggestion"] = i
                best = score
        if time.monotonic() - start > timeout:
            raise ValueError("TIMEOUT")
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
        IndexError,
        RecursionError,
    ) as exc:
        return {
            "state": "FALLBACK",
            "official": "NO_OP",
            "suggestion": "NO_OP",
            "training": False,
            "reason": str(exc)
            if isinstance(exc, ValueError)
            and str(exc)
            in {
                "REVOKED",
                "DIGEST",
                "VERSION",
                "MISSING",
                "MODEL_MISSING",
                "OUT_OF_RANGE",
                "TIMEOUT",
            }
            else "UNAVAILABLE",
        }
    return result
