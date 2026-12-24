"""Regenerate the synthetic planning benchmark. No access to article data."""

import argparse
import csv
import json
import random
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from statistics import mean, median

from . import ALGORITHMS, plan


def scenario(n, density, chain, fault, seed):
    rng = random.Random(seed)
    actions = []
    chain_size = min(n - 1, 3 if chain == "short" else 6)
    for i in range(n):
        key = f"a{i}"
        a = {
            "id": key,
            "gain": rng.randint(-4, 9),
            "cost": rng.randint(1, 4),
            "risk": rng.randrange(3),
            "provides": [f"f{i}"],
        }
        if i < chain_size:
            a.update(
                gain=25 if i == chain_size - 1 else (-1 if i == 0 else 0),
                cost=1,
                risk=0,
            )
            if i:
                a["requires"] = [f"f{i - 1}"]
        else:
            req = rng.sample(range(i), rng.randint(0, min(density, i)))
            a["requires"] = [f"f{j}" for j in req]
            if rng.random() < 0.15:
                a["invalidates"] = [f"f{rng.randrange(i)}"]
            if rng.random() < 0.2:
                a["excludes"] = [f"a{rng.randrange(i)}"]
            if rng.random() < 0.15:
                a["limit"] = 2
        actions.append(a)
    actions[0]["evidence"] = ["permission"]
    actions[-1].update(provides=["f0", f"f{n - 1}"], cost=2, requires=[], risk=0)
    actions[-1].pop("invalidates", None)
    return {
        "source": "SYNTHETIC",
        "budget": 10,
        "risk_budget": 5,
        "steps": 4 if chain == "short" else 6,
        "spent": int(fault),
        "failures": ["a0"] if fault else [],
        "authorized": ["permission", "secondary"],
        "revocations": {2: ["permission"], 3: ["secondary"]} if fault else {},
        "actions": actions,
        "synergy": [
            {"members": ["a1", "a2"], "gain": rng.randint(1, 8)},
            {"members": ["a1", f"a{n - 1}"], "gain": rng.randint(-4, 8)},
        ],
    }


def valid(p, r):
    """Independent replay of the benchmark subset, without World or State."""
    table = {a["id"]: a for a in p["actions"]}
    path = r["operations"]
    if len(path) > p["steps"]:
        return False
    cost = risk = value = 0
    auth = set(p["authorized"])
    used = set()
    tags = set()
    done = []
    for i, k in enumerate(path, 1):
        a = table[k]
        if k in p["failures"] or done.count(k) >= a.get("limit", 1):
            return False
        if not set(a.get("requires", ())) <= tags:
            return False
        if any(
            k in table[j].get("excludes", ()) or j in a.get("excludes", ())
            for j in done
        ):
            return False
        cost += a["cost"]
        risk += a["risk"]
        value += a["gain"]
        tags.difference_update(a.get("invalidates", ()))
        tags.update(a["provides"])
        done.append(k)
        used.update(a.get("evidence", ()))
        auth.difference_update(p["revocations"].get(i, ()))
        if not used <= auth:
            return False
    value += sum(b["gain"] for b in p["synergy"] if set(b["members"]) <= set(done))
    return (
        cost + p["spent"] <= p["budget"]
        and risk <= p["risk_budget"]
        and (cost, risk, value) == (r["cost"], r["risk"], r["gain"])
    )


def run_case(cfg):
    n, density, chain, fault, seed = cfg
    p = scenario(*cfg)
    small = n == 6
    limits = (
        {"node_limit": 2400, "time_ms": 1500}
        if small
        else {"node_limit": 320, "time_ms": 40}
    )
    results = [plan(p, k, seed=seed, **limits) for k in ALGORITHMS]
    exhaustive = next(r for r in results if r["algorithm"] == "EXHAUSTIVE_SEARCH")
    if small and not exhaustive["optimal"]:
        raise RuntimeError("truth unavailable")
    truth = exhaustive["gain"] if small else None
    ref = max(r["gain"] for r in results)
    rows = []
    for r in results:
        violation = not valid(p, r)
        if truth is not None and (
            r["gain"] > truth
            or r["bound"] < truth
            or r["optimal"]
            and r["gain"] != truth
        ):
            raise RuntimeError(f"proof mismatch: {cfg}, {r}")
        rows.append(
            dict(
                n=n,
                density=density,
                chain=chain,
                fault=fault,
                seed=seed,
                **limits,
                **{
                    k: r[k]
                    for k in (
                        "algorithm",
                        "gain",
                        "cost",
                        "risk",
                        "nodes",
                        "elapsed_ms",
                        "peak_bytes",
                        "stop_reason",
                        "optimal",
                        "bound",
                        "cp_status",
                        "cp_branches",
                    )
                },
                truth=truth,
                hit=int(r["gain"] == truth) if small else None,
                true_gap=truth - r["gain"] if small else None,
                observed_gap=ref - r["gain"],
                budget_utilization=r["spent"] / p["budget"],
                failure=int(violation or r["stop_reason"].startswith("CP_")),
                fallback=int(bool(r["fallback"])),
                violations=int(violation),
                operations=" ".join(r["operations"]),
            )
        )
    return rows


def summarize(rows):
    records = []
    for n, alg in product((6, 12, 20, 40, 80), ALGORITHMS):
        group = [r for r in rows if r["algorithm"] == alg and r["n"] == n]
        stats = {
            k: mean(r[k] for r in group)
            for k in (
                "observed_gap",
                "nodes",
                "elapsed_ms",
                "peak_bytes",
                "budget_utilization",
                "failure",
                "fallback",
                "optimal",
            )
        }
        records.append(
            dict(
                n=n,
                algorithm=alg,
                count=len(group),
                hit=mean(r["hit"] for r in group) if n == 6 else None,
                true_gap=mean(r["true_gap"] for r in group) if n == 6 else None,
                median_ms=median(r["elapsed_ms"] for r in group),
                violations=sum(r["violations"] for r in group),
                **stats,
            )
        )
    return records


def export(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    cases = [
        (*case[:-1], 42001 + i)
        for i, case in enumerate(
            product(
                (6, 12, 20, 40, 80),
                (1, 3, 6),
                ("short", "long"),
                (False, True),
                range(9),
            )
        )
    ]
    with (args.output / "instances.jsonl").open("w", encoding="utf-8") as out:
        for case in cases:
            out.write(json.dumps({"config": case, "problem": scenario(*case)}) + "\n")
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = [r for group in pool.map(run_case, cases) for r in group]
    export(args.output / "runs.csv", rows)
    export(args.output / "summary.csv", summarize(rows))
    print(len(cases), len(rows), sum(r["violations"] for r in rows), "violations")


if __name__ == "__main__":
    main()
