"""Historical development-only comparison. No prediction is used to change policy."""

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.special import betaln, softmax
from sklearn.linear_model import MultiTaskElasticNet
from sklearn.preprocessing import StandardScaler

from scripts.bt_history import table, write


def posterior(groups, events, query):
    """Group-specific Bernoulli rates. Uniform discrete hyperprior; integrate group rates."""
    grid = (np.arange(99) + 0.5) / 99
    a, b = 12 * grid, 12 * (1 - grid)
    ll = np.zeros(len(grid))
    stats = defaultdict(lambda: [0, 0])
    for g, e in zip(groups, events, strict=True):
        stats[g][0] += int(e)
        stats[g][1] += 1
    for k, n in stats.values():
        ll += betaln(a + k, b + n - k) - betaln(a, b)
    pi = softmax(ll) @ grid
    return np.array([(stats[g][0] + 12 * pi) / (stats[g][1] + 12) for g in query])


def fit(rows):
    x = np.asarray(
        [
            [float(r[f]) for f in ("cost", "a", "b", "probe", "relative", "visibility")]
            + [int(r["arm"] == "A3")]
            for r in rows
        ]
    )
    y = np.asarray([[int(r[k]) for k in ("dc", "da")] for r in rows])
    g = np.asarray([r["arm"] for r in rows])
    fam = np.asarray([r["family"] for r in rows])
    folds = np.asarray([int(r["fold"]) for r in rows])
    reward = y.mean(axis=1)
    assert all(float(r["y"]) == z for r, z in zip(rows, reward, strict=True))
    assert len(set(folds)) == 5
    records = []
    for f in sorted(set(folds)):
        tr = folds != f
        te = ~tr
        if set(fam[tr]) & set(fam[te]):
            raise ValueError("cross-fold family")
        sc = StandardScaler().fit(x[tr])
        model = MultiTaskElasticNet(alpha=0.03, l1_ratio=0.5, max_iter=10000).fit(
            sc.transform(x[tr]), y[tr]
        )
        joint = model.predict(sc.transform(x[te]))
        yy = reward[tr]

        def probability(mask, events, yy=yy, tr=tr, te=te):
            return posterior(g[tr][mask], events[mask], g[te])

        change = probability(np.ones(len(yy), bool), yy != 0)
        pos = probability(yy != 0, yy > 0)
        up = probability(yy > 0, yy == 1)
        down = probability(yy < 0, yy == -1)
        pred = change * (pos * (0.5 + 0.5 * up) - (1 - pos) * (0.5 + 0.5 * down))
        for j, i in enumerate(np.flatnonzero(te)):
            records.append(
                {
                    "family": fam[i],
                    "arm": g[i],
                    "fold": f,
                    "observed": reward[i],
                    "change": change[j],
                    "positive_given_change": pos[j],
                    "hierarchical": pred[j],
                    "multi_correct": joint[j, 0],
                    "multi_adopted": joint[j, 1],
                    "multi": joint[j].mean(),
                    "zero": 0,
                }
            )
    return records


def metrics(records):
    y = np.array([r["observed"] for r in records])
    out = []
    for m in ["zero", "hierarchical", "multi"]:
        pred = np.array([r[m] for r in records])
        err = abs(pred - y)
        out.append(
            {
                "model": m,
                "n": len(y),
                "mae": err.mean(),
                "nonzero": int((y != 0).sum()),
                "nonzero_mae": err[y != 0].mean(),
                "zero_mae": err[y == 0].mean(),
                "rmse": np.sqrt(np.mean(err**2)),
            }
        )
    return out


if __name__ == "__main__":
    data = [r for r in table(Path(sys.argv[1]) / "menu.csv") if r["arm"] != "A0"]
    scores = fit(data)
    write(Path(sys.argv[2]) / "sparse-oof.csv", scores)
    write(Path(sys.argv[2]) / "sparse-metrics.csv", metrics(scores))
    print(metrics(scores))
