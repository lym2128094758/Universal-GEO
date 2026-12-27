"""Development-only family split, offline selection, cost and drift ledger."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np

from geo.build_learning.methods import (
    empirical_bayes,
    gbdt,
    linear,
    nearest,
    predict_gbdt,
    ranker,
)
from geo.build_lifecycle.drift import monitor
from geo.build_strategy import fingerprint
from scripts.rd2_audit225 import read, store
from scripts.rd2_shadow287 import governance
from scripts.rd3_measure361 import exact


def compare(rows):
    if len({r["family"] for r in rows}) != len(rows):
        raise ValueError("Duplicate family")
    rows = sorted(rows, key=lambda r: fingerprint("287:" + r["family"]))
    sectors = sorted({r["sector"] for r in rows})

    def features(r, k):
        e = r["estimates"]
        return [
            1,
            e["O"] / 100,
            (e[k] - e["O"]) / 100,
            float(k == "S"),
            float(k == "P"),
            *[float(s == r["sector"]) for s in sectors],
        ]

    cut = len(rows) // 2
    train = rows[:cut]
    data = [(r, k) for r in train for k in r["estimates"]]
    x = np.array([features(r, k) for r, k in data])
    y = np.array(
        [r["observations"][k]["hit"] - r["observations"]["O"]["hit"] for r, k in data]
    )
    w = linear(x, y)
    trees = gbdt(x, y, rounds=8)
    weights = ranker(x, y, [r["family"] for r, k in data])
    prior = empirical_bayes([r["sector"] + k for r, k in data], (y > 0).astype(int))
    records = []
    for r in rows[cut:]:
        keys = list(r["estimates"])
        a = np.array([features(r, k) for k in keys])
        neighbors = [np.array([y[j] for j, _ in nearest(x, z, k=8)]) for z in a]
        scores = {
            "LINEAR": np.column_stack((np.ones(len(a)), a)) @ w,
            "RANK": a @ weights,
            "GBDT": predict_gbdt(trees, a),
            "NEAREST": [z.mean() for z in neighbors],
            "LOWER": [
                0 if k == "O" else z.mean() - 1.96 * z.std() / np.sqrt(len(z))
                for k, z in zip(keys, neighbors, strict=True)
            ],
            "EB_WIN": [
                prior["posterior"].get(r["sector"] + k, prior["prior_mean"])
                for k in keys
            ],
        }
        picks = {key: keys[int(np.argmax(score))] for key, score in scores.items()}
        picks.update(
            {
                k: r["choices"][k]
                for k in (
                    "NO_OP",
                    "HINDSIGHT",
                    "RANDOM",
                    "CHEAPEST",
                    "GREEDY",
                    "STATIC_CP_SAT",
                )
            }
        )
        records.append(
            {
                "family": r["family"],
                "choices": picks,
                "observed": {p: r["observations"][k] for p, k in picks.items()},
            }
        )
    losses = [
        int(
            r["observations"]["O"]["context"]
            > r["observations"][r["choices"]["SENTENCE"]]["context"]
        )
        for r in rows
    ]
    alerts = monitor(losses[:cut], losses[cut:])
    summary = {
        p: {
            m: sum(r["observed"][p][m] or 0 for r in records)
            for m in ("hit", "context", "other")
        }
        for p in records[0]["choices"]
    }
    return records, {
        "n_train": cut,
        "n_replay": len(records),
        "other_n": sum(r["observed"]["NO_OP"]["other"] is not None for r in records),
        "order_only": {k: alerts[k] for k in ("EWMA", "CUSUM")},
        "policies": summary,
        "prior": prior,
        "governance": governance(),
        "weights_changed": 0,
        "training_business": 0,
    }


def power():
    rng = np.random.default_rng(31337)
    rows = []
    for n in (12, 90, 180, 360, 720):
        samples = rng.multinomial(n, [0.15, 0.05, 0.8], size=2000)
        p = np.array([exact(int(a), int(b)) for a, b, _ in samples])
        rows.append(
            {
                "families": n,
                "nominal": float(np.mean(p < 0.05)),
                "bonferroni": float(np.mean(p < 0.05 / 15)),
            }
        )
    return rows


def ledger(root, rows):
    jobs = [
        read(p)
        for p in sorted((root / "BUILD-327/jobs").glob("?????.json"))
        if p.stem.isdigit()
    ]
    by_family = {r["family"]: r for r in rows}
    if len(jobs) != len(by_family):
        raise ValueError("Missing diagnosis")
    calls = Counter()
    for task in read(root / "BUILD-337/assignment-local.json"):
        if task["packet"] and task["arm"] == "A5":
            calls[task["packet"]["operation"]] += 2
    cards = []
    for i in range(1, 19):
        strategy = f"STR_CORE_{i:04}"
        candidates = [
            (j["result"]["family"], o)
            for j in jobs
            for o in j["result"]["options"]
            if o["strategy"] == strategy
        ]
        exposure = Counter(o["operation"] for _, o in candidates)
        selected = [
            by_family[k]
            for k, c in candidates
            if c["independent"]["status"] == "SOURCE_EXACT"
        ]
        delta = [
            r["observations"]["S"]["hit"] - r["observations"]["O"]["hit"]
            for r in selected
        ]
        sectors = sorted({r["sector"] for r in selected})
        failure = Counter(code for k, c in candidates for code in c["codes"])
        cards.append(
            {
                "strategy": strategy,
                "strategy_version": "P1",
                "operation_version": "BUILD-327",
                "scope": "source-only first query",
                "source": "BUILD-327 + BUILD-383",
                "model_manifest": "RD3-P1",
                "A5_calls": sum(n for k, n in calls.items() if k[3:5] == strategy[-2:]),
                "operations": dict(exposure),
                "drafts": len(candidates),
                "families": len({k for k, c in candidates}),
                "wp13": sum(c["verdict"] == "PASS" for k, c in candidates),
                "source_exact": len(selected),
                "retained": 0,
                "positive": delta.count(1) if delta else None,
                "negative": delta.count(-1) if delta else None,
                "edit_chars": sum(c["edited_characters"] for k, c in candidates),
                "failure_codes": dict(failure),
                "sector_effect": {
                    s: sum(
                        v
                        for r, v in zip(selected, delta, strict=True)
                        if r["sector"] == s
                    )
                    for s in sectors
                },
                "validation_seconds": None,
                "status": "REVIEW_CONTEXT_LOSS"
                if selected
                else "UNCONFIRMED"
                if candidates
                else "UNTRIED",
                "uncertainty": "developer replay, no gold",
                "review": "PENDING",
                "expires": None,
                "publish": False,
            }
        )
    return cards


def main(root):
    rows = read(root / "BUILD-383/replay-local.json")
    out = root / "BUILD-390"
    out.mkdir(exist_ok=True)
    records, summary = compare(rows)
    store(out / "scores-local.json", records)
    store(out / "aggregate.json", summary)
    store(out / "ledger.json", ledger(root, rows))
    (root / "BUILD-395").mkdir(exist_ok=True)
    store(root / "BUILD-395/power.json", power())
    print(summary["policies"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    main(p.parse_args().root)
