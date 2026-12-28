"""GEO-V4-05. Source-locked historical replay, calibration and shadow training."""

import json
import math
import platform
import random
import sys
import time
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression, MultiTaskElasticNet, Ridge
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.preprocessing import StandardScaler

from geo.studio import engine_shadow, v4_reward
from scripts.engine_train import key
from scripts.engine_v2_width import write
from scripts.engine_v3_models import boost, pairs, snapshot
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze

SEED = 41805
REGRESSORS = (
    "zero",
    "mean",
    "empirical_bayes",
    "ridge",
    "M04",
    "hurdle",
    "boost",
    "multi",
)
RANKERS = (
    "original",
    "fixed",
    "rule",
    "M05",
    "pair_lr",
    "bt",
    "pair_boost",
    "hurdle",
    "ridge",
    "boost",
    "multi",
)


def split_families(families):
    f = sorted(set(families))
    if len(f) != 120:
        raise ValueError("development cohort")
    random.Random(SEED).shuffle(f)
    return {
        k: "train" if i < 72 else "calibrate" if i < 90 else "test"
        for i, k in enumerate(f)
    }


def group(rows):
    g = defaultdict(list)
    for r in rows:
        g[r["family"]].append(r)
    return g


def observations(base):
    root = next(base.glob("GEO-ENGINE-V3/14_*"))
    v2 = next(base.glob("GEO-ENGINE-V2/10_*"))
    data, _ = snapshot(root)
    orig = {d["id"]: d for d in read(v2 / "sealed/design.json")}
    split = split_families(r["family"] for r in data)
    keys = defaultdict(set)
    versions = {}
    pin = read(base / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json")[
        "qwen25_15b"
    ]
    result = []
    for k, g in group(data).items():
        doc = orig[k]
        source = doc["text"]
        vs = read(root / "dev" / (k + ".json"))["items"]
        b = next(r for r in g if r["arm"] == "A0")
        if source != vs["A0"]["text"]:
            raise ValueError("origin")
        for r in g:
            operation = (
                "E06"
                if r["arm"] == "A3"
                else {
                    "ORIGINAL": "A0",
                    "LEAD": "lead",
                    "BIND": "bind_block",
                    "QA": "qa",
                }[r["method"]]
            )
            v = vs[r["arm"]]["text"]
            if not np.allclose(
                v4_reward.vector(source, doc["questions"], v, operation),
                r["x"],
                rtol=0,
                atol=1e-12,
            ):
                raise ValueError("feature mismatch")
            keys[r["request"]].add(k)
            rec = read(
                (v2 if r["prior"] else root) / "cache" / (r["request"] + ".json")
            )
            if rec["key"] != r["request"] or rec["kind"] != "answer":
                raise ValueError("receipt mismatch")
            if (
                rec["model_version"] != pin
                or file_hash_legacy(rec["prompt"]) != rec["prompt_hash"]
                or (rec["seed"], rec["temperature"], rec["limit"], rec["constrained"])
                != (137, 0.0, 165, True)
            ):
                raise ValueError("incompatible receipt")
            identity = (
                rec["key"],
                rec["raw"],
                rec["finish"],
                r["parsed"],
                r["correct"],
                r["strict"],
            )
            if versions.setdefault(rec["prompt_hash"], identity) != identity:
                raise ValueError("inconsistent cache reuse")
            ok = bool(r["parsed"] and b["parsed"])
            dy = [r["correct"] - b["correct"], r["strict"] - b["strict"]]
            if sum(dy) / 2 != r["y"]:
                raise ValueError("target mismatch")
            result.append(
                r
                | {
                    "y": r["y"] if ok else None,
                    "tasks": dy if ok else None,
                    "split": split[k],
                    "operation": operation,
                    "tokens": rec["usage"]["total_tokens"],
                    "seconds": rec["elapsed"],
                    "same_prompt": r["request"] == b["request"],
                    "changed": v != source,
                }
            )
    if any(len(k) > 1 for k in keys.values()):
        raise ValueError("request across families")
    return result


def logistic(x, y):
    if len(set(y)) < 2:
        p = (1 + sum(y)) / (2 + len(y))
        return [0.0] * x.shape[1] + [math.log(p / (1 - p))]
    m = LogisticRegression(C=0.2, max_iter=1500).fit(x, y)
    return [*m.coef_[0].tolist(), m.intercept_[0].item()]


def fit_hurdle(train, calibration=()):
    if not train or any(r["y"] is None or r["split"] != "train" for r in train):
        raise ValueError("unfit labels")
    if set(group(train)) & set(group(calibration)) or any(
        r["split"] != "calibrate" or r["y"] is None for r in calibration
    ):
        raise ValueError("calibration leakage")
    edit = [r for r in train if r["arm"] != "A0"]
    y = np.array([r["y"] for r in edit], dtype=float)
    if not any(y):
        raise ValueError("no preference")
    scaler = StandardScaler().fit([r["x"] for r in edit])
    x = scaler.transform([r["x"] for r in edit])
    model = {
        "state": "SHADOW",
        "version": v4_reward.VERSION,
        "features": v4_reward.COLUMNS,
        "mean": scaler.mean_.tolist(),
        "scale": scaler.scale_.tolist(),
        "change": logistic(x, y != 0),
        "positive": logistic(x[y != 0], y[y != 0] > 0),
        "large_up": logistic(x[y > 0], y[y > 0] == 1),
        "large_down": logistic(x[y < 0], y[y < 0] == -1),
    }
    # Only the change intercept sees calibration labels. Shrink toward the training fit.
    cal = [r for r in calibration if r["arm"] != "A0"]
    if cal:
        logits = (
            scaler.transform([r["x"] for r in cal]) @ np.array(model["change"][:-1])
            + model["change"][-1]
        )
        target = sum(r["y"] != 0 for r in cal)
        shift = 0.0
        for _ in range(12):
            p = 1 / (1 + np.exp(-np.clip(logits + shift, -40, 40)))
            shift -= (sum(p) - target + 4 * shift) / (sum(p * (1 - p)) + 4)
        model["change"][-1] += float(shift)
    x = scaler.transform([r["x"] for r in train])
    diff, label, w, _ = pairs(train, x, np.array([r["y"] for r in train]))
    bt = LogisticRegression(C=0.1, fit_intercept=False, max_iter=1500).fit(
        diff, label, sample_weight=w
    )
    model["rank"] = [*bt.coef_[0].tolist(), 0.0]
    return model


def fit_all(train, cal, test, legacy):
    model = fit_hurdle(train, cal)
    edit = [r for r in train if r["arm"] != "A0"]
    scaler = StandardScaler().fit([r["x"] for r in edit])
    x = scaler.transform([r["x"] for r in edit])
    y = np.array([r["y"] for r in edit])
    v = scaler.transform([r["x"] for r in test])
    reg = Ridge(alpha=12).fit(x, y)
    multi = MultiTaskElasticNet(alpha=0.03, l1_ratio=0.5, max_iter=10000).fit(
        x, [r["tasks"] for r in edit]
    )
    tree = boost().fit(x, y)
    means = defaultdict(list)
    for r in edit:
        means[r["operation"]].append(r["y"])
    # Estimate between-method variance net of sampling variance; cap shrinkage.
    ys = [np.mean(g) for g in means.values()]
    v_within = np.mean([np.var(g) for g in means.values()])
    v_between = max(
        1e-6, np.var(ys) - np.mean([np.var(g) / len(g) for g in means.values()])
    )
    alpha = np.clip(v_within / v_between, 1, 100)

    def eb(a):
        sub = means[a]
        return (sum(sub) + alpha * y.mean()) / (len(sub) + alpha)

    xv = scaler.transform([r["x"] for r in train])
    diff, label, w, _ = pairs(train, xv, np.array([r["y"] for r in train]))
    linear = LogisticRegression(C=0.1, max_iter=1500).fit(diff, label)
    ranktree = boost().fit(diff, label, sample_weight=w)
    pred = {
        "ridge": reg.predict(v),
        "multi": multi.predict(v).mean(axis=1),
        "boost": tree.predict(v),
        "pair_lr": linear.decision_function(v),
    }
    results = []
    for i, r in enumerate(test):
        z = v4_reward.estimate(model, r["x"])
        m04, m05 = engine_shadow.predict(legacy, r["x"][:14], False)
        original = r["arm"] == "A0"
        p = {k: float(a[i]) for k, a in pred.items()}
        p.update(
            zero=0.0,
            mean=float(y.mean()),
            empirical_bayes=float(eb(r["operation"])),
            M04=m04,
            M05=m05,
            bt=z["rank"],
            hurdle=z["expected_gain"],
            p_change=z["p_change"],
            uncertainty=z["uncertainty"],
            fixed=int(r["arm"] == "A3"),
            original=int(original),
            rule=int(r["rule"]),
        )
        if original:
            p.update(
                dict.fromkeys([*REGRESSORS, "M05", "p_change", "uncertainty"], 0.0)
            )
        results.append(r | p | {"index": i})
    for g in group(results).values():
        m = v[[r["index"] for r in g]]
        n = len(g)
        score = ranktree.predict(
            (m[:, None, :] - m[None, :, :]).reshape(-1, m.shape[1])
        ).reshape(n, n)
        for r, s in zip(g, (score - score.T).mean(axis=1), strict=True):
            r["pair_boost"] = float(s)
    return model, results


def metrics(rows):
    test = [r for r in rows if r["arm"] != "A0" and r["y"] is not None]
    y = np.array([r["y"] for r in test])
    nz = y != 0
    out = []
    for name in REGRESSORS:
        z = np.array([r[name] for r in test])
        prob = np.array([r["p_change"] for r in test]) if name == "hurdle" else None
        # For score-only models absolute expected gain induces a ranking, not a probability.
        proxy = abs(z) if prob is None else prob
        ece = None
        if prob is not None:
            bins = np.minimum((prob * 10).astype(int), 9)
            ece = sum(
                abs(np.sum(prob[bins == k] - nz[bins == k])) for k in set(bins)
            ) / len(y)
        err = abs(z - y)
        out.append(
            {
                "model": name,
                "n": len(y),
                "nonzero": sum(nz),
                "missing": sum(r["arm"] != "A0" and r["y"] is None for r in rows),
                "mae": err.mean(),
                "rmse": np.sqrt(np.mean(err**2)),
                "nz_mae": err[nz].mean(),
                "auc": roc_auc_score(nz, proxy),
                "average_precision": average_precision_score(nz, proxy),
                "ece": ece,
                "brier": None if prob is None else np.mean((prob - nz) ** 2),
            }
        )
    return out


def rank_summary(rows):
    groups = group(rows)
    choices = []
    out = []
    for name in RANKERS:
        match = []
        best = []
        regrets = []
        wins = 0.0
        count = 0
        matched = 0
        for k, g in groups.items():
            original = next(r for r in g if r["arm"] == "A0")
            fixed = next((r for r in g if r["arm"] == "A3"), original)
            pick = max(g, key=lambda r: (r[name], r["arm"] == "A0"))
            complete = all(z["y"] is not None for z in g)
            choices.append(
                {
                    "family": k,
                    "policy": name,
                    "arm": pick["arm"],
                    "net": pick["y"],
                    "fixed": fixed["y"],
                    "complete": int(complete),
                }
            )
            if pick["y"] is not None:
                matched += 1
            if not complete:
                continue
            for a, b in combinations(g, 2):
                if a["y"] == b["y"]:
                    continue
                d = (a[name] - b[name]) * (a["y"] - b["y"])
                wins += 1 if d > 0 else 0.5 if d == 0 else 0
                count += 1
            match.append(pick["y"])
            best.append(max(r["y"] for r in g))
            regrets.append(fixed["y"] - pick["y"])
        y = np.array(match)
        z = np.array(best)
        n = sum(z > 0)
        out.append(
            {
                "policy": name,
                "families": len(groups),
                "complete": len(y),
                "missing_selected": len(groups) - matched,
                "pair_accuracy": wins / count if count else None,
                "unequal_pairs": count,
                "beneficial_families": n,
                "miss_rate": sum((z > 0) & (y < z)) / n if n else None,
                "negative_rate": np.mean(y < 0),
                "danger_rate": None,
                "regret_to_fixed": np.mean(regrets),
                "observed_net": y.mean(),
                "commercial_net": None,
            }
        )
    return out, choices


def run(base, out):
    t = time.perf_counter()
    out.mkdir(parents=True, exist_ok=True)
    rows = observations(base)
    ids = {k: g[0]["split"] for k, g in group(rows).items()}
    freeze(out, {"reward-split.json": ids})
    valid = [r for r in rows if r["y"] is not None]
    train, cal, test = [
        [r for r in (rows if mode == "test" else valid) if r["split"] == mode]
        for mode in ("train", "calibrate", "test")
    ]
    legacy = next(base.glob("GEO-ENGINE-V1/02_*/model-v2"))
    snap = read(legacy / "snapshot.json")
    lock = read(legacy / "training.json")
    if (
        key(snap) != lock["snapshot"]
        or file_hash(legacy / "model.json") != lock["model"]
    ):
        raise ValueError("legacy model")
    if {r["source"] for r in snap} & {
        file_hash_legacy(r["items"]["A0"]["text"])
        for r in (
            read(p) for p in next(base.glob("GEO-ENGINE-V3/14_*/dev")).glob("*.json")
        )
    }:
        raise ValueError("legacy overlap")
    model, scores = fit_all(train, cal, test, read(legacy / "model.json"))
    freeze(out, {"reward-model.json": model, "outcomes-local.json": rows})
    version = file_hash(out / "reward-model.json")
    v4_reward.read_model(out / "reward-model.json", version)
    rank, choices = rank_summary(scores)
    write(out / "v4-errors.csv", metrics(scores))
    write(out / "v4-ranking.csv", rank)
    write(out / "v4-picks.csv", choices)
    write(
        out / "v4-predictions.csv",
        [
            {
                k: r[k]
                for k in [
                    "family",
                    "arm",
                    "y",
                    "p_change",
                    "uncertainty",
                    *dict.fromkeys([*REGRESSORS, *RANKERS]),
                ]
            }
            for r in scores
        ],
    )
    info = {
        "seed": SEED,
        "split": dict(Counter(ids.values())),
        "records": len(rows),
        "missing_edits": sum(r["y"] is None and r["arm"] != "A0" for r in rows),
        "train_rows": len(train),
        "cal_rows": len(cal),
        "test_rows": len(test),
        "observed_edits": sum(r["arm"] != "A0" for r in valid),
        "unique_prompts": len({r["request"] for r in rows}),
        "status": "SHADOW",
        "weights_promoted": 0,
        "model_sha256": version,
        "legacy_snapshot": lock["snapshot"],
        "python": platform.python_version(),
        "sklearn": sklearn.__version__,
        "numpy": np.__version__,
        "seconds": time.perf_counter() - t,
    }
    (out / "training-local.json").write_text(
        json.dumps(info, indent=2), encoding="utf8"
    )
    print(info)


def file_hash_legacy(text):
    from geo.build_strategy import fingerprint

    return fingerprint(text)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
