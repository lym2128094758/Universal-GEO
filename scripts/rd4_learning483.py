"""Frozen partition offline replay. Nothing here updates the production policy."""

import argparse
from pathlib import Path
from statistics import mean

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
from scripts.rd2_audit225 import read, store
from scripts.rd2_shadow287 import governance
from scripts.rd3_runner import code_hash, execute
from scripts.rd4_matrix421 import metrics
from scripts.rd4_planning474 import ARMS


def feat(r, k):
    v = r["forecast"][k]
    return [
        1.0,
        v[0],
        mean(v[1:]),
        min(v),
        max(v),
        r["costs"][k] / 100,
        len(v) / 10,
        *[float(k == a) for a in ARMS],
    ]


def study(train, test, seed):
    if {r["family"] for r in train} & {r["family"] for r in test}:
        raise ValueError("Leakage")
    rng = np.random.default_rng(seed)
    sampled = [train[i] for i in rng.choice(len(train), size=len(train), replace=True)]
    observations = [(i, r, k) for i, r in enumerate(sampled) for k in r["forecast"]]
    x = np.array([feat(r, k) for i, r, k in observations])
    y = np.array([r["actual"][k]["net"] for i, r, k in observations])
    prior = empirical_bayes([k for _, _, k in observations], (y > 0).astype(int))
    w = linear(x, y)
    rank = ranker(x, y, [str(i) for i, _, _ in observations])
    model = gbdt(x, y, rounds=12)
    out = []
    for r in test:
        keys = list(r["forecast"])
        a = np.array([feat(r, k) for k in keys])
        near = [np.array([y[i] for i, _ in nearest(x, z, k=12)]) for z in a]
        scores = {
            "RIDGE": np.column_stack((np.ones(len(a)), a)) @ w,
            "RANK": a @ rank,
            "TREE": predict_gbdt(model, a),
            "EB_WIN": [prior["posterior"].get(k, prior["prior_mean"]) for k in keys],
            "NEAREST": [v.mean() for v in near],
            "LCB": [v.mean() - 1.96 * v.std() / np.sqrt(len(v)) for v in near],
        }
        choices = {m: keys[int(np.argmax(v))] for m, v in scores.items()}
        choices.update(
            {
                k: r["choices"][k]
                for k in [
                    "NO_OP",
                    "MEMOIZED_DP",
                    "ROBUST",
                    "SHORT",
                    "PARAGRAPH",
                    "HINDSIGHT",
                ]
            }
        )
        choices["RANDOM"] = str(rng.choice(keys))
        out.append(
            {
                "family": r["family"],
                "choices": choices,
                "net": {m: r["actual"][k]["net"] for m, k in choices.items()},
            }
        )
    return {
        "n_train": len(train),
        "unique": len({r["family"] for r in sampled}),
        "seed": seed,
        "records": out,
        "means": {m: mean(r["net"][m] for r in out) for m in out[0]["net"]},
    }


def main(root):
    p = root / "BUILD-474/replay-local.json"
    allrows = read(p)
    rows = [r for r in allrows if r["partition"] != "legacy_dev"]
    assert len({r["family"] for r in rows}) == len(rows)
    out = root / "BUILD-483"
    seeds = read(root / "protocols/RD4-P1/seed_manifest.json")["seeds"]
    summary = {}
    for group in ("family_test", "source_transfer"):
        train = [r for r in rows if r["partition"] == "development"]
        test = [r for r in rows if r["partition"] == group]
        if group == "source_transfer":
            assert not {r["group"] for r in train} & {r["group"] for r in test}
        runs = execute(
            out / group,
            seeds,
            {
                "code": code_hash(
                    [Path(__file__), p, Path("src/geo/build_learning/methods.py")]
                )
            },
            lambda s, train=train, test=test: study(train, test, s),
        )
        summary[group] = {
            m: metrics(
                [
                    mean(run["records"][i]["net"][m] for run in runs)
                    for i in range(len(test))
                ]
            )
            for m in runs[0]["means"]
        }
        drift = monitor(
            *[[int(r["actual"]["E06"]["worst"] < 0) for r in g] for g in [train, test]]
        )
        summary[group]["drift"] = {k: drift[k] for k in ("EWMA", "CUSUM")}
    store(
        out / "aggregate.json",
        summary | {"governance": governance(), "production_weights_updated": 0},
    )
    print(
        {
            g: [(k, round(v["mean"], 4)) for k, v in a.items() if k != "drift"]
            for g, a in summary.items()
        }
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    main(p.parse_args().root)
