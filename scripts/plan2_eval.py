"""Matched, held-out budgets and the static projection counterfactual."""

import csv
import json
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path
from statistics import fmean
from time import perf_counter_ns

from geo.build_planning import ALGORITHMS, plan
from geo.build_planning.adaptive import recommend
from geo.build_planning.benchmark import scenario, valid


def write(out, name, rows):
    with (out / name).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def static(p):
    return {
        **p,
        "revocations": {},
        "actions": [
            {**a, "provides": [], "requires": [], "limit": 1, "invalidates": []}
            for a in p["actions"]
        ],
    }


def evaluate(root):
    out = root / "04_规划算法独立评价"
    out.mkdir(exist_ok=True, parents=True)
    old = root.parent / "GEO-SYSTEM-BUILD-001" / "05_规划"
    audit = []
    for line in (old / "instances.jsonl").read_text(encoding="utf8").splitlines():
        cfg = json.loads(line)["config"]
        if cfg[0] != 6:
            continue
        p = scenario(*cfg)
        assert json.loads(json.dumps(p)) == json.loads(line)["problem"]
        for mode, case in [("original", p), ("static", static(p))]:
            exact = plan(case, "MEMOIZED_DP", node_limit=20000, time_ms=2500)
            cp = plan(case, "STATIC_CP_SAT", time_ms=800)
            assert exact["optimal"] and valid(case, cp)
            audit.append(
                {
                    "config": str(cfg),
                    "mode": mode,
                    "oracle": exact["gain"],
                    "cp": cp["gain"],
                    "hit": int(cp["gain"] == exact["gain"]),
                    "initial_locked": sum(
                        bool(a.get("requires")) for a in case["actions"]
                    ),
                    "path": " ".join(cp["operations"]),
                    "optimal_path": " ".join(exact["operations"]),
                    "native": cp["cp_status"],
                }
            )
    write(out, "static.csv", audit)
    rows = []
    choices = []
    for n, seed, chain, policy in product(
        (12, 32, 64), (860151, 860152, 860153), ("short", "long"), ("time", "nodes")
    ):
        p = scenario(n, seed % 4 + 1, chain, seed % 2 == 0, seed)
        limits = (
            {"node_limit": 250000, "time_ms": 65}
            if policy == "time"
            else {"node_limit": 350, "time_ms": 1500}
        )
        start = perf_counter_ns()
        rec = recommend(p, **limits)
        overhead = (perf_counter_ns() - start) / 1e6
        res = {}
        for algo in ALGORITHMS:
            r = plan(p, algo, seed=seed, **limits)
            assert valid(p, r) and r["bound"] >= r["gain"]
            res[algo] = r
        high = min(r["bound"] for r in res.values())
        low = max(r["gain"] for r in res.values())
        best = min(res, key=lambda k: (-res[k]["gain"], res[k]["elapsed_ms"]))
        assert high >= low
        key = dict(n=n, seed=seed, chain=chain, policy=policy, **limits)
        choices.append(
            {
                **key,
                "selected": rec["algorithm"],
                "oracle": best,
                "lower": low,
                "upper": high,
                "gap": high - low,
                "selection_ms": overhead,
                "reason": rec["reasons"][0],
            }
        )
        for label in [*res, "ADAPTIVE", "ORACLE"]:
            algo = {"ADAPTIVE": rec["algorithm"], "ORACLE": best}.get(label, label)
            r = res[algo]
            rows.append(
                {
                    **key,
                    "label": label,
                    "algorithm": algo,
                    "gain": r["gain"],
                    "regret": low - r["gain"],
                    "upper": high,
                    "gap": high - r["gain"],
                    "cost": r["cost"],
                    "nodes": r["nodes"],
                    "ms": r["elapsed_ms"] + (overhead if label == "ADAPTIVE" else 0),
                    "peak_python_bytes": r["peak_bytes"],
                    "stop": r["stop_reason"],
                    "cp": r["cp_status"],
                    "branches": r["cp_branches"],
                    "path": " ".join(r["operations"]),
                }
            )
    write(out, "holdout.csv", rows)
    write(out, "decisions.csv", choices)
    groups = defaultdict(list)
    for r in rows:
        groups[r["policy"], r["label"]].append(r)
    score = [
        {
            "policy": k[0],
            "algorithm": k[1],
            "mean_regret": fmean(r["regret"] for r in rs),
            "mean_ms": fmean(r["ms"] for r in rs),
            "mean_gap": fmean(r["gap"] for r in rs),
            "matches": sum(r["regret"] == 0 for r in rs),
        }
        for k, rs in groups.items()
    ]
    write(out, "scores.csv", score)
    print(
        {
            m: sum(r["hit"] for r in audit if r["mode"] == m)
            for m in ("static", "original")
        }
    )
    print([r for r in score if r["algorithm"] == "ADAPTIVE"])
    print("selection ms", fmean(x["selection_ms"] for x in choices))


if __name__ == "__main__":
    evaluate(Path(sys.argv[1]))
