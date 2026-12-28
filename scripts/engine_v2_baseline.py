"""Rebuild V1 counts from observation-level data without importing training code."""

import csv
import json
import statistics as st
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path


def baseline():
    def rows(n, name):
        with Path(f"research/review/engine0{n}/{name}.csv").open(
            encoding="utf-8-sig"
        ) as f:
            return list(csv.DictReader(f))

    y = rows(2, "results")
    by = defaultdict(list)
    for z in y:
        by[z["family"]].append(float(z["y"]))
    policies = defaultdict(list)
    for z in rows(2, "policies"):
        policies[z["policy"]].append(float(z["delta"]))
    c = {(x["family"], x["arm"]): x for x in rows(3, "candidates")}
    d = {z["family"]: z for z in rows(3, "decisions")}
    assert len(c) == len(rows(3, "candidates"))
    o = {
        (z["family"], z["arm"]): z
        for z in rows(3, "observations")
        if z["batch"] == "primary"
        and z["role"] == "hidden0"
        and z["model"] == "qwen25_15b"
    }
    widths = []
    counts = Counter()
    totals = {}
    for f in d:
        widths.append(
            len(
                {
                    x["body"]
                    for (g, a), x in c.items()
                    if f == g and a != "A0" and x["ranked"] == "1"
                }
            )
        )
        for a in ["A3", "A6"]:
            z = c[f, a]
            counts[
                a + "_" + "".join(z[k] for k in ["changed", "eligible", "ranked"])
            ] += 1
    for a in ["A0", "A3", "A13", "model"]:
        obs = []
        for f, decision in d.items():
            k = decision.get(a, a)
            obs.append(o[f, k if c[f, k]["eligible"] == "1" else "A0"])
        totals[a] = [sum(int(x[k]) for x in obs) for k in ["correct", "adopted"]]
    seq = [z for z in rows(3, "order") if z["step"] == "2"]
    return {
        "pairs": len(y),
        "families": len(by),
        "targets": Counter(z["y"] for z in y),
        "preferences": sum(
            a != b for v in by.values() for a, b in combinations([0] + v, 2)
        ),
        "mae": {
            k: st.mean(abs(float(z[k]) - float(z["y"])) for z in y)
            for k in ("ridge", "zero")
        },
        "policies": {k: st.mean(v) for k, v in policies.items()},
        "stages": counts,
        "ranked": Counter(a for (f, a), z in c.items() if z["ranked"] == "1"),
        "width": Counter(widths),
        "outcomes": totals,
        "duplicate": sum(int(z["duplicate"]) for z in seq),
        "second": Counter(z["gate"] for z in seq),
    }


if __name__ == "__main__":
    print(json.dumps(baseline(), indent=2))
