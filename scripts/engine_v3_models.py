"""V3 grouped development models. Only released design features at inference. No production loader."""

import json
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import HuberRegressor, LogisticRegression, Ridge
from sklearn.metrics import ndcg_score
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze


def pairs(data, x, y):
    by = defaultdict(list)
    for i, r in enumerate(data):
        by[r["family"]].append(i)
    mat = []
    weights = []
    ties = 0
    for block in by.values():
        useful = []
        for i, j in combinations(block, 2):
            if y[i] == y[j]:
                ties += 1
            else:
                useful.append((x[i] - x[j]) * np.sign(y[i] - y[j]))
        for diff in useful:
            mat.append(diff)
            weights.append(1 / len(useful))
    if not mat:
        raise ValueError("No comparable pairs")
    a = np.asarray(mat)
    return np.vstack([a, -a]), np.repeat([1, 0], len(a)), np.tile(weights, 2), ties


def snapshot(root):
    lock = read(root / "dev-lock.json")
    rows = []
    acq = []
    seen = set()
    if len(lock) != 120:
        raise ValueError("incomplete development set")
    for k, h in sorted(lock.items()):
        f = root / "dev" / (k + ".json")
        if not k.startswith("V") or file_hash(f) != h:
            raise ValueError("wrong cohort")
        group = read(f)
        items = group["items"]
        obs = read(root / "observed" / f.name)
        if {r["arm"] for r in obs} != {
            n for n, x in items.items() if x["allowed"]
        } or len({r["arm"] for r in obs}) != len(obs):
            raise ValueError("missing or duplicate response")
        base = items["A0"]["text"]
        if base in seen:
            raise ValueError("duplicate origin")
        seen.add(base)
        for r in obs:
            x = items[r["arm"]]
            if (
                r["family"] != k
                or r["x"] != x["features"]
                or len(r["x"]) != 20
                or r["business"] is not None
            ):
                raise ValueError("feature boundary")
            rows.append(r)
        acq.append(
            {
                "family": k,
                "topic": group["sector"],
                "observed": len(obs),
                "methods": len({r["method"] for r in obs}),
                "risk_rejected": sum(not x["allowed"] for x in items.values()),
                "response_range": max(x["y"] for x in obs) - min(x["y"] for x in obs),
                "boundary": len({x["hit"] for x in obs}) > 1,
                "unknown": sum(not x["parsed"] for x in obs),
            }
        )
    return rows, acq


def boost():
    return GradientBoostingRegressor(
        n_estimators=35,
        max_depth=2,
        min_samples_leaf=10,
        random_state=73027,
        learning_rate=0.055,
    )


def train(data, ids, test):
    tr = [data[i] for i in ids]
    ts = [data[i] for i in test]
    y = np.array([r["y"] for r in tr])
    x = np.asarray([r["x"] for r in tr])
    v = np.asarray([r["x"] for r in ts])
    sc = StandardScaler().fit(x)
    x = sc.transform(x)
    v = sc.transform(v)
    base = [2, 3, 4, 5, 6, 7, 8, 11, 14, 15, 16, 17]
    fit = {"scaler": sc, "pre_indices": base}
    pred = {"zero": np.zeros(len(v))}
    for name, est, idx in (
        ("pre_ridge", Ridge(alpha=12), base),
        ("post_ridge", Ridge(alpha=12), list(range(18))),
        ("ridge", Ridge(alpha=12), list(range(20))),
        ("huber", HuberRegressor(alpha=1, max_iter=2000), list(range(20))),
        ("tree", boost(), list(range(20))),
    ):
        fit[name] = est.fit(x[:, idx], y)
        pred[name] = est.predict(v[:, idx])
    change = LogisticRegression(C=0.2, max_iter=1000).fit(x, y != 0)
    magnitude = Ridge(alpha=12).fit(x[y != 0], y[y != 0])
    direction = LogisticRegression(C=0.2, max_iter=1000).fit(x, np.sign(y))
    fit.update(change=change, magnitude=magnitude, direction=direction)
    p = change.predict_proba(v)[:, 1]
    pred["two_stage"] = p * magnitude.predict(v)
    pred["direction"] = direction.predict_proba(v) @ direction.classes_
    means = defaultdict(list)
    for z in tr:
        means[z["method"]].append(z["y"])
    for size, name in [(0, "stratum"), (12, "shrink")]:
        pred[name] = np.array(
            [
                (sum(means[z["method"]]) + size * y.mean())
                / (len(means[z["method"]]) + size)
                if means[z["method"]]
                else y.mean()
                for z in ts
            ]
        )
    diff, label, weights, ties = pairs(tr, x, y)
    for name, intercept, weight in [("pair_lr", True, None), ("bt", False, weights)]:
        model = LogisticRegression(C=0.1, fit_intercept=intercept, max_iter=1000).fit(
            diff, label, sample_weight=weight
        )
        fit[name] = model
        pred[name] = model.decision_function(v)
    pairtree = boost().fit(diff, label, sample_weight=weights)
    fit["pairtree"] = pairtree
    by = defaultdict(list)
    for j, r in enumerate(ts):
        by[r["family"]].append(j)
    pairscore = np.zeros(len(ts))
    for ix in by.values():
        a = v[ix]
        n = len(ix)
        m = pairtree.predict(
            (a[:, None, :] - a[None, :, :]).reshape(-1, a.shape[1])
        ).reshape(n, n)
        pairscore[ix] = (m - m.T).mean(axis=1)
    pred["pairtree"] = pairscore
    return (
        [
            dict(
                family=r["family"],
                arm=r["arm"],
                topic=r["topic"],
                method=r["method"],
                y=r["y"],
                rule=r["rule"],
                p_change=p[i],
                **{k: val[i] for k, val in pred.items()},
            )
            for i, r in enumerate(ts)
        ],
        fit,
        len(label) // 2,
        ties,
    )


def rank(rows):
    by = defaultdict(list)
    for r in rows:
        by[r["family"]].append(r)
    summary = []
    for name in [
        "original",
        "short",
        "conservative",
        "simple",
        "pair_lr",
        "bt",
        "pairtree",
        "two_stage",
        "ridge",
        "tree",
        "oracle",
    ]:
        line = []
        for block in by.values():
            y = np.array([r["y"] for r in block])

            def value(r, name=name):
                if name == "original":
                    return float(r["arm"] == "A0")
                if name == "short":
                    return float(r["arm"] == "A3")
                if name == "conservative":
                    return float(r["rule"])
                if name == "simple":
                    return float(r["method"] == "QA")
                if name == "oracle":
                    return r["y"]
                return r[name]

            a = np.array([value(r) for r in block])
            i = max(range(len(a)), key=lambda j: (a[j], block[j]["arm"] == "A0"))
            gain = y[i]
            best = max(y)
            rel = y - min(y)
            nd = (
                ndcg_score(rel[None, :], a[None, :])
                if len(y) > 1 and rel.max() > 0
                else None
            )
            line.append(
                [
                    best - gain,
                    gain,
                    gain < 0,
                    best > 0 and gain < best,
                    block[i]["arm"] == "A0",
                    nd,
                    block[i]["topic"],
                ]
            )
        groups = defaultdict(list)
        for x in line:
            groups[x[-1]].append(x[1])
        summary.append(
            {
                "policy": name,
                "n": len(line),
                "regret": np.mean([x[0] for x in line]),
                "gain": np.mean([x[1] for x in line]),
                "wrong": np.mean([x[2] for x in line]),
                "miss": np.mean([x[3] for x in line]),
                "retain": np.mean([x[4] for x in line]),
                "ndcg": np.mean([x[5] for x in line if x[5] is not None]),
                "worst_topic": min(np.mean(g) for g in groups.values()),
            }
        )
    return summary


def assess(rows):
    results = []
    r = [x for x in rows if x["arm"] != "A0"]
    y = np.array([x["y"] for x in r])
    for k in (
        "zero",
        "stratum",
        "pre_ridge",
        "post_ridge",
        "ridge",
        "huber",
        "tree",
        "two_stage",
        "direction",
        "shrink",
    ):
        a = np.array([x[k] for x in r])
        err = np.abs(a - y)
        d = np.where(abs(a) < 0.05, 0, np.sign(a))
        by = defaultdict(list)
        topics = defaultdict(list)
        for row, e in zip(r, err, strict=True):
            by[row["family"]].append(e)
            topics[row["topic"]].append(e)
        rng = np.random.default_rng(73027)
        idx = rng.integers(len(by), size=(5000, len(by)))
        ci = np.quantile(
            np.array([sum(x) for x in by.values()])[idx].sum(axis=1)
            / np.array([len(x) for x in by.values()])[idx].sum(axis=1),
            [0.025, 0.975],
        )
        results.append(
            {
                "model": k,
                "n": len(r),
                "mae": err.mean(),
                "low": ci[0],
                "high": ci[1],
                "rmse": np.mean(err**2) ** 0.5,
                "direction": np.mean(d == np.sign(y)),
                "nonzero": np.mean(d[y != 0] != 0),
                "positive": np.mean(d[y > 0] > 0),
                "negative": np.mean(d[y < 0] < 0),
                "bias": np.mean(a - y),
                "worst_topic": max(np.mean(g) for g in topics.values()),
            }
        )
    return results


def run(root, out):
    out.mkdir(exist_ok=True, parents=True)
    data, acq = snapshot(root)
    freeze(out, {"development.json": data})
    write(
        out / "priority.csv",
        sorted(
            acq,
            key=lambda r: (
                -r["response_range"],
                -int(r["boundary"]),
                -r["risk_rejected"],
                r["family"],
            ),
        ),
    )
    group = [r["family"] for r in data]
    predictions = []
    for fold, (tr, te) in enumerate(GroupKFold(5).split(data, groups=group)):
        assert not set(np.array(group)[tr]) & set(np.array(group)[te])
        result, _, _, _ = train(data, tr, te)
        predictions.extend([r | {"fold": fold} for r in result])
    write(out / "oof.csv", predictions)
    write(out / "metrics.csv", assess(predictions))
    write(out / "ranking.csv", rank(predictions))
    _, fit, count, ties = train(data, range(len(data)), range(len(data)))
    joblib.dump(fit, out / "M04-M05.joblib", compress=3)
    z = [r for r in predictions if r["arm"] != "A0"]
    cal = []
    for j in range(10):
        sub = [r for r in z if min(9, int(r["p_change"] * 10)) == j]
        if sub:
            cal.append(
                {
                    "decile": j,
                    "n": len(sub),
                    "forecast": np.mean([r["p_change"] for r in sub]),
                    "actual": np.mean([r["y"] != 0 for r in sub]),
                }
            )
    write(out / "calibration.csv", cal)
    summary = {
        "rows": len(data),
        "families": len(set(group)),
        "arms": dict(Counter(r["method"] for r in data)),
        "methods_per_family": dict(Counter(r["methods"] for r in acq)),
        "labels": dict(Counter(r["y"] for r in data if r["arm"] != "A0")),
        "pairs": count,
        "ties": ties,
        "missed": sum(1 - r["parsed"] for r in data),
        "ece": sum(abs(x["actual"] - x["forecast"]) * x["n"] for x in cal) / len(z),
        "state": "SHADOW",
        "production_updates": 0,
        "paid_calls": 0,
    }
    (out / "fit.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print(summary)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
