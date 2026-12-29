"""Standard-library checks of all anonymized study cells and the paired endpoints."""

import csv
import json
import math
import random
import sys
from pathlib import Path

ARMS = ("ORIGINAL", "MID", "FOCUS", "MOVE", "GEO", "PICK")
VIEWS = ("raw", "preview", "technical")
METRICS = (
    "observed",
    "correct",
    "cited",
    "strict",
    "wrong_source",
    "unsupported",
    "abstained",
)
FLAGS = ("generated", "review", "technical", "changed")
IDS = tuple(f"R{i:03}" for i in range(1, 161))


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def checked(rows):
    by = {}
    for r in rows:
        k, a, v = r["id"], r["arm"], r["view"]
        key = (k, a, v)
        require(k in IDS and a in ARMS and v in VIEWS and key not in by, "cell key")
        by[key] = r
        require(
            r["state"] in ("UNCHANGED", "MISSING", "HARD_BLOCK", "REVIEW_REQUIRED"),
            "state",
        )
        require(all(r[x] in ("0", "1") for x in (*FLAGS, "observed")), "flag")
        obs = r["observed"] == "1"
        require(obs == (r["reply"] == "complete"), "observed")
        require(
            all((r[x] in ("0", "1") if obs else r[x] == "") for x in METRICS[1:]),
            "missing score",
        )
        if r["strict"] == "1":
            require(
                r["cited"] == r["correct"] == "1"
                and r["wrong_source"] == r["unsupported"] == r["abstained"] == "0",
                "strict",
            )
        require(
            (r["review"] == "1") == (r["state"] == "REVIEW_REQUIRED"), "eligibility"
        )
        require(
            (r["generated"] == "1")
            == (r["state"] in ("HARD_BLOCK", "REVIEW_REQUIRED")),
            "change",
        )
        require(
            r["technical"] <= r["review"]
            and (not r["alerts"] or r["state"] == "HARD_BLOCK"),
            "technical",
        )
        require(
            r["changed"]
            == r[
                {"raw": "generated", "preview": "review", "technical": "technical"}[v]
            ],
            "retention",
        )
        require(
            r["tokens"].isdigit() and (a == "GEO" or r["tokens"] == "0"),
            "generation cost",
        )
        require(a == "PICK" or a == r["method"], "method")
    require(len(by) == len(ARMS) * len(VIEWS) * len(IDS), "incomplete")
    for k in IDS:
        base = by[k, "ORIGINAL", "raw"]
        require(base["state"] == "UNCHANGED", "original")
        picked = next(
            (x for x in ("MOVE", "FOCUS") if by[k, x, "raw"]["review"] == "1"),
            "ORIGINAL",
        )
        for v in VIEWS:
            require(by[k, "PICK", v] == by[k, picked, v] | {"arm": "PICK"}, "selection")
            for a in ARMS:
                r = by[k, a, v]
                raw = by[k, a, "raw"]
                require(
                    all(
                        r[x] == raw[x]
                        for x in (
                            "state",
                            "generated",
                            "review",
                            "technical",
                            "method",
                            "tokens",
                            "alerts",
                            "generation",
                        )
                    ),
                    "version drift",
                )
                ref = raw if v == "raw" or r["changed"] == "1" else base
                if v == "raw" and r["state"] == "UNCHANGED":
                    ref = base
                require(
                    all(r[x] == ref[x] for x in (*METRICS, "reply", "used")),
                    "answer drift",
                )
    return by


def exact(w, l):
    n = w + l
    return min(1.0, 2 * sum(math.comb(n, j) for j in range(min(w, l) + 1)) / 2**n)


def paired(by, other):
    pair = [(by[k, "PICK", "preview"], by[k, other, "preview"]) for k in IDS]
    diff = [int(x["strict"] or 0) - int(y["strict"] or 0) for x, y in pair]
    w, l = diff.count(1), diff.count(-1)
    complete = [
        d
        for d, (x, y) in zip(diff, pair, strict=True)
        if x["observed"] == y["observed"] == "1"
    ]
    rng = random.Random(61207)
    boot = sorted(sum(rng.choices(diff, k=len(diff))) / len(diff) for _ in range(10000))
    return {
        "other": other,
        "wins": w,
        "losses": l,
        "ties": len(diff) - w - l,
        "delta": sum(diff) / len(diff),
        "ci": [boot[249], boot[9749]],
        "complete": len(complete),
        "observed_delta": sum(complete) / len(complete) if complete else None,
        "bounds": [
            (sum(diff) - sum(y["observed"] == "0" for x, y in pair)) / len(diff),
            (sum(diff) + sum(x["observed"] == "0" for x, y in pair)) / len(diff),
        ],
        "p": exact(w, l),
    }


def summarize(rows):
    by = checked(rows)
    totals = []
    for a in ARMS:
        for v in VIEWS:
            group = [by[k, a, v] for k in IDS]
            result = {
                x: sum(int(r[x] or 0) for r in group)
                for x in (*FLAGS, *METRICS, "tokens")
            }
            changed = [k for k in IDS if by[k, a, v]["changed"] == "1"]
            paired_delta = [
                int(by[k, a, v]["strict"]) - int(by[k, "ORIGINAL", "raw"]["strict"])
                for k in changed
                if by[k, a, v]["observed"]
                == by[k, "ORIGINAL", "raw"]["observed"]
                == "1"
            ]
            totals.append(
                {
                    "arm": a,
                    "view": v,
                    "n": len(group),
                    **result,
                    "missing": len(group) - result["observed"],
                    "blocked": sum(x["state"] == "HARD_BLOCK" for x in group),
                    "changed_observed": len(paired_delta),
                    "up": paired_delta.count(1),
                    "down": paired_delta.count(-1),
                    "same": paired_delta.count(0),
                }
            )
    pairs = sorted([paired(by, a) for a in ("ORIGINAL", "GEO")], key=lambda r: r["p"])
    pairs[0]["holm"] = min(1, 2 * pairs[0]["p"])
    pairs[1]["holm"] = max(pairs[0]["holm"], pairs[1]["p"])
    return {
        "cells": len(by),
        "summaries": totals,
        "primary": pairs,
        "both_reviewable": sum(
            by[k, "MOVE", "raw"]["review"] == by[k, "FOCUS", "raw"]["review"] == "1"
            for k in IDS
        ),
    }


def verify(root):
    with (root / "ledger.csv").open(encoding="utf-8-sig", newline="") as f:
        values = summarize(list(csv.DictReader(f)))
    require(
        values == json.loads((root / "summary.json").read_bytes()), "aggregate mismatch"
    )
    with (root / "summary.csv").open(encoding="utf-8-sig", newline="") as f:
        require(
            list(csv.DictReader(f))
            == [{k: str(v) for k, v in r.items()} for r in values["summaries"]],
            "summary csv mismatch",
        )
    return {"verified": True, "cells": values["cells"], "primary": values["primary"]}


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]))))
