"""Grouped, offline experiments only. No production parameter changes."""

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import HuberRegressor, LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

from geo.studio.engine_shadow import predict
from scripts.engine_train import fit, grouped, key
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read


def run(folder, dest):
    dest.mkdir(exist_ok=True, parents=True)
    data = read(folder / "snapshot.json")
    if key(data) != read(folder / "training.json")["snapshot"]:
        raise ValueError("snapshot")
    groups = grouped(data)
    folds = {g: int(key([3102, g])[:8], 16) % 5 for g in groups}
    results = []
    ranks = []
    for fold in range(5):
        train = [x for x in data if folds[x["family"]] != fold]
        test = [x for x in data if folds[x["family"]] == fold]
        assert not {x["source"] for x in train} & {x["source"] for x in test}
        y = np.array([x["target"] for x in train])
        scaler = StandardScaler()
        X = scaler.fit_transform([x["features"] for x in train])
        V = scaler.transform([x["features"] for x in test])
        change = (
            LogisticRegression(C=0.2, max_iter=2000)
            .fit(X, y != 0)
            .predict_proba(V)[:, 1]
        )
        cond = Ridge(alpha=12).fit(X[y != 0], y[y != 0]).predict(V)
        models = {
            "zero": np.zeros(len(test)),
            "mean": np.repeat(y.mean(), len(test)),
            "ridge": Ridge(alpha=12).fit(X, y).predict(V),
            "huber": HuberRegressor(alpha=1, max_iter=2000).fit(X, y).predict(V),
            "two_stage": change * cond,
            "tree": GradientBoostingRegressor(
                n_estimators=24,
                max_depth=1,
                learning_rate=0.05,
                min_samples_leaf=12,
                random_state=42,
            )
            .fit(X, y)
            .predict(V),
        }
        old = fit(train)
        pairs = []
        for block in grouped(train).values():
            pts = [(0, np.zeros(X.shape[1]))] + [
                (r["target"], np.array(r["features"]) / scaler.scale_) for r in block
            ]
            for j, (val, z) in enumerate(pts):
                for other, x in pts[:j]:
                    if val != other:
                        pairs.append((z - x) * np.sign(val - other))
        D = np.array(pairs)
        bt = LogisticRegression(C=0.1, fit_intercept=False, max_iter=1000).fit(
            np.vstack([D, -D]), np.repeat([1, 0], len(D))
        )
        for i, z in enumerate(test):
            pred = {k: float(v[i]) for k, v in models.items()}
            peers = [r["target"] for r in train if r["arm"] == z["arm"]]
            pred["shrink"] = (sum(peers) + 12 * y.mean()) / (len(peers) + 12)
            assert abs(pred["ridge"] - predict(old, z["features"], False)[0]) < 1e-6
            results.append(
                {
                    "family": z["family"],
                    "arm": z["arm"],
                    "fold": fold,
                    "y": z["target"],
                    "p_change": float(change[i]),
                    "v1rank": predict(old, z["features"], False)[1],
                    "bt": float(
                        bt.decision_function([z["features"] / scaler.scale_])[0]
                    ),
                    "cost": z["features"][9],
                    **pred,
                }
            )
    write(dest / "oof.csv", results)
    metrics = []
    for k in [*models, "shrink"]:
        y = np.array([r["y"] for r in results])
        p = np.array([r[k] for r in results])
        sign = np.where(abs(p) < 0.05, 0, np.sign(p))
        metrics.append(
            {
                "model": k,
                "mae": np.mean(abs(y - p)),
                "rmse": np.mean((y - p) ** 2) ** 0.5,
                "direction": np.mean(sign == np.sign(y)),
                "nonzero_recall": np.mean(sign[y != 0] != 0),
                "negative_recall": np.mean(sign[y < 0] < 0),
                "bias": np.mean(p - y),
            }
        )
    write(dest / "metrics.csv", metrics)
    for f in groups:
        arms = [z for z in results if z["family"] == f]
        options = [{k: 0 for k in arms[0]} | {"arm": "A0"}, *arms]
        oracle = max(options, key=lambda r: r["y"])
        choices = {
            k: max(options, key=lambda r: r[k])
            for k in ("bt", "v1rank", "two_stage", "ridge")
        }
        choices.update(
            original=options[0],
            fixed=next((r for r in arms if r["arm"] == "A3"), options[0]),
            low_growth=min(arms, key=lambda r: abs(r["cost"])),
            oracle=oracle,
            conservative=max(
                options, key=lambda r: r["two_stage"] - 0.02 * abs(r["cost"])
            ),
        )
        for k, z in choices.items():
            ranks.append(
                {
                    "family": f,
                    "policy": k,
                    "choice": z["arm"],
                    "gain": z["y"],
                    "regret": oracle["y"] - z["y"],
                    "error": int(z["y"] < 0),
                    "wrong_replace": int(z["arm"] != "A0" and z["y"] <= 0),
                    "miss": int(z["arm"] == "A0" and oracle["y"] > 0),
                }
            )
    write(dest / "ranking.csv", ranks)
    summary = []
    for k in choices:
        rows = [r for r in ranks if r["policy"] == k]
        summary.append(
            {
                "policy": k,
                "correct": np.mean([r["regret"] == 0 for r in rows]),
                **{
                    n: np.mean([r[n] for r in rows])
                    for n in ("gain", "regret", "error", "wrong_replace", "miss")
                },
            }
        )
    write(dest / "rank_metrics.csv", summary)
    d = defaultdict(list)
    for r in results:
        d[int(r["p_change"] * 5)].append(r)
    write(
        dest / "reliability.csv",
        [
            {
                "bin": k,
                "n": len(v),
                "predicted": np.mean([r["p_change"] for r in v]),
                "observed": np.mean([r["y"] != 0 for r in v]),
            }
            for k, v in sorted(d.items())
        ],
    )
    print(len(results), len(groups))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
