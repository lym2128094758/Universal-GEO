"""BT004-C historical shadow study. No gold evidence, answers or citations at selection."""

import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    average_precision_score,
    precision_recall_curve,
    roc_auc_score,
)
from sklearn.preprocessing import StandardScaler

from scripts.bt2_rank_audit import save, write
from scripts.bt3_gain_policy import COLUMNS as FEATURES
from scripts.bt3_gain_policy import feature_vector, select
from scripts.bt3_gain_stats import grouped, interval, observations, table
from scripts.bt4_gain_contrast import contrast, uncertainty
from scripts.bt4_gain_lifecycle import run as lifecycle
from scripts.bt4_gain_sampling import audit, sample_cost

MODELS = ("zero", "prior", "bayes", "ridge", "pair", "tree", "chain", "staged")
STAGES = ("packed_target", "joint", "correct", "adopted")
CANDIDATES = (
    "family",
    "id",
    "edit",
    "eligible",
    "operation",
    "B8",
    "B9",
    "visible0",
    "visible1",
    *FEATURES,
)


def partition(family, fold):
    d = (int(family[1:]) - 2 * fold) % 10
    return (
        "test"
        if d < 2
        else "validation"
        if d == 2
        else "calibration"
        if d == 3
        else "train"
    )


def predict_fold(rows, fold):
    x = np.array([feature_vector(r) for r in rows], float)
    if not np.isfinite(x).all() or any(r["role"] or not r["eligible"] for r in rows):
        raise ValueError("incomplete design or ineligible pool")
    families = np.array([r["family"] for r in rows])
    count = Counter(families)
    weight = np.array([1 / count[f] for f in families])
    masks = np.array([partition(f, fold) for f in families])
    train, val, cal, test = [
        masks == k for k in ("train", "validation", "calibration", "test")
    ]
    z = StandardScaler().fit(x[train], sample_weight=weight[train]).transform(x)
    y = np.array([r["adopted"] for r in rows])
    prior = float(np.average(y[train], weights=weight[train]))
    ops = np.array([r["operation"] for r in rows])
    # Partial pooling: operation posterior shrunk to global, then visible coverage within operation.
    high = np.array([r["coverage"] >= 0.5 for r in rows])

    def shrink(mask, parent, mass):
        return (np.dot(weight[mask], y[mask]) + parent * mass) / (
            weight[mask].sum() + mass
        )

    def bayes(mass):
        p = np.empty(len(rows))
        for op in np.unique(ops):
            m = ops == op
            parent = shrink(train & m, prior, mass)
            for flag in (False, True):
                leaf = m & (high == flag)
                p[leaf] = shrink(leaf & train, parent, mass)
        return p

    def classifier(target, mask, c):
        if len(set(target[mask])) < 2:
            return np.full(
                len(y),
                (np.dot(weight[mask], target[mask]) + 1) / (weight[mask].sum() + 2),
            )
        return (
            LogisticRegression(C=c, max_iter=500)
            .fit(z[mask], target[mask], sample_weight=weight[mask])
            .predict_proba(z)[:, 1]
        )

    def chain(c):
        # Only the *intersection* with earlier events is nested. Raw observations need not be.
        mask = train.copy()
        parts = {}
        for field in STAGES:
            target = np.array([r[field] for r in rows], int)
            parts["p_" + field] = classifier(target, mask, c)
            mask &= target.astype(bool)
        if not np.array_equal(mask, train & (y == 1)):
            raise ValueError("strict label inconsistent with archived four-event chain")
        return np.prod(list(parts.values()), axis=0), parts

    def joint_fit(c):
        # Learn the observed joint distribution, including disjoint and non-nested states.
        # R is absent from the historical archive. Never impute it from citation labels.
        states = np.array(
            [
                "".join(
                    str(int(v))
                    for v in (
                        r["packed_target"],
                        r["joint"],
                        r["correct"],
                        r["target"] and r["supported"],
                        r["adopted"],
                    )
                )
                for r in rows
            ]
        )
        model = LogisticRegression(C=c, max_iter=500).fit(
            z[train], states[train], sample_weight=weight[train]
        )
        probs = model.predict_proba(z)
        marginals = {
            "joint_p_" + k: probs[:, [s[j] == "1" for s in model.classes_]].sum(axis=1)
            for j, k in enumerate(("K", "S", "A", "V", "strict"))
        }
        return marginals["joint_p_strict"], marginals

    def pair(c):
        differences = []
        weights = []
        for f in sorted(set(families[train])):
            pairs = [
                (i, j)
                for i, j in combinations(np.flatnonzero(families == f), 2)
                if y[i] != y[j]
            ]
            for i, j in pairs:
                differences.append((z[i] - z[j]) * (y[i] - y[j]))
                weights.append(1 / len(pairs))
        if not differences:
            return np.full(len(y), prior)
        d = np.array(differences)
        m = LogisticRegression(C=c, fit_intercept=False, max_iter=500).fit(
            np.vstack([d, -d]), np.repeat([1, 0], len(d)), sample_weight=weights * 2
        )
        return m.predict_proba(z)[:, 1]

    def ridge(c):
        return np.clip(
            Ridge(alpha=c)
            .fit(z[train], y[train], sample_weight=weight[train])
            .predict(z),
            0,
            1,
        )

    def tree(depth):
        return (
            GradientBoostingClassifier(
                n_estimators=40,
                learning_rate=0.05,
                min_samples_leaf=15,
                max_depth=depth,
                random_state=41004,
            )
            .fit(x[train], y[train], sample_weight=weight[train])
            .predict_proba(x)[:, 1]
        )

    predictions = {"zero": np.zeros(len(y)), "prior": np.full(len(y), prior)}
    fits = []
    for name, fn, grid in (
        ("ridge", ridge, [2, 20]),
        ("tree", tree, [1, 2]),
        ("pair", pair, [0.05, 0.5]),
        ("bayes", bayes, [3, 12]),
        ("chain", lambda c: chain(c)[0], [0.1, 1]),
        ("staged", lambda c: joint_fit(c)[0], [0.1, 1]),
    ):
        options = []
        for c in grid:
            raw = fn(c)
            # Validation is weighted by family. Pairwise scores use ranking, not absolute calibration.
            loss = (
                1 - roc_auc_score(y[val], raw[val], sample_weight=weight[val])
                if name == "pair" and len(set(y[val])) == 2
                else np.average((raw[val] - y[val]) ** 2, weights=weight[val])
            )
            options.append((float(loss), c, raw))
        loss, c, raw = min(options, key=lambda t: t[0])
        if name == "chain":
            _, parts = chain(c)
        if name == "staged":
            _, jointparts = joint_fit(c)
            parts.update(jointparts)
        # Positive-slope logit recalibration, with intercept-only fallback on reversed ordering.
        logits = np.log(np.clip(raw, 1e-5, 1 - 1e-5) / np.clip(1 - raw, 1e-5, 1))[
            :, None
        ]
        if len(set(y[cal])) > 1:
            fit = LogisticRegression(C=1, max_iter=500).fit(
                logits[cal], y[cal], sample_weight=weight[cal]
            )
            slope = max(0.0, float(fit.coef_[0, 0]))
            intercept = float(fit.intercept_[0])
        else:
            slope = 0.0
        if not slope:
            rate = (np.dot(weight[cal], y[cal]) + 1) / (weight[cal].sum() + 2)
            intercept = float(np.log(rate / (1 - rate)))
        predictions[name] = 1 / (1 + np.exp(-intercept - slope * logits[:, 0]))
        fits.append(
            {
                "fold": fold,
                "model": name,
                "chosen": c,
                "validation_loss": loss,
                "slope": slope,
                "intercept": intercept,
            }
        )
    return [
        dict(
            family=rows[i]["family"],
            id=rows[i]["id"],
            fold=fold,
            label=int(y[i]),
            **{k: float(v[i]) for k, v in (predictions | parts).items()},
        )
        for i in np.flatnonzero(test)
    ], fits


def metrics(predictions):
    scores = []
    curves = []
    pr = []
    for cohort in ("ALL", "F", "G"):
        sub = [
            p for p in predictions if cohort == "ALL" or p["family"].startswith(cohort)
        ]
        y = np.array([r["label"] for r in sub])
        groups = grouped(sub, ("family",))
        for name in MODELS:
            p = np.array([r[name] for r in sub])
            ranks = [
                (a[name] - b[name]) * (a["label"] - b["label"])
                for group in groups.values()
                for a, b in combinations(group, 2)
                if a["label"] != b["label"]
            ]
            brier = float(np.mean((y - p) ** 2))
            _, lo, hi = interval(
                {k: [(r[name] - r["label"]) ** 2 for r in v] for k, v in groups.items()}
            )
            scores.append(
                {
                    "cohort": cohort,
                    "model": name,
                    "n": len(y),
                    "positive": int(y.sum()),
                    "mae": float(np.mean(abs(y - p))),
                    "rmse": brier**0.5,
                    "brier": brier,
                    "family_brier_low": lo,
                    "family_brier_high": hi,
                    "auroc": float(roc_auc_score(y, p)),
                    "auprc": float(average_precision_score(y, p)),
                    "rank_pairs": len(ranks),
                    "rank_accuracy": float(
                        np.mean([1 if d > 0 else 0.5 if d == 0 else 0 for d in ranks])
                    )
                    if ranks
                    else None,
                }
            )
            for j in range(10):
                take = np.minimum(9, (10 * p).astype(int)) == j
                curves.append(
                    {
                        "cohort": cohort,
                        "model": name,
                        "bin": j,
                        "n": int(take.sum()),
                        "pred": float(p[take].mean()) if take.any() else None,
                        "observed": float(y[take].mean()) if take.any() else None,
                    }
                )
            precision, recall, t = precision_recall_curve(y, p)
            for i, threshold in enumerate(t):
                pr.append(
                    {
                        "cohort": cohort,
                        "model": name,
                        "threshold": threshold,
                        "precision": precision[i],
                        "recall": recall[i],
                    }
                )
    return scores, curves, pr


def frontier(group, vector):
    def dominates(a, b):
        return all(x >= y for x, y in zip(a, b, strict=True)) and a != b

    return [
        r
        for r in group
        if not any(dominates(vector(other), vector(r)) for other in group)
    ]


def decide(group, pred, old):
    """Historical, qualified rows only. No downstream labels may enter this function."""
    if any(
        set(r) != set(CANDIDATES) or any(r[k] is None for k in CANDIDATES)
        for r in group
    ):
        raise ValueError("incomplete or unauthorized decision fields")
    choices = select(group, old)
    a = choices["original"]

    def score(r, key="staged"):
        return pred[r["family"], r["id"]][key]

    def diff(r, k):
        return r[k] - a[k]

    def worst(r):
        return min(diff(r, "visible0"), diff(r, "visible1"))

    def gain(r):
        return score(r) - score(a)

    def risk(r):
        return (
            min(score(r, k) - score(a, k) for k in ("staged", "ridge", "tree"))
            + 0.1 * min(0.0, diff(r, "visible1"))
            + 0.1 * min(0.0, diff(r, "coverage"))
            - 0.02 * r["cost"]
        )

    def vector(r):
        return (score(r), r["visible0"], r["visible1"], r["coverage"], -r["cost"])

    def best(pool, fn):
        return max(pool, key=lambda r: (fn(r), -r["cost"], -r["edit"]))

    def weighted(r):
        return (
            gain(r)
            + 0.1 * diff(r, "visible0")
            + 0.05 * diff(r, "visible1")
            - 0.02 * r["cost"]
        )

    out = {
        k: choices[k]
        for k in (
            "original",
            "cheap_layout",
            "safe_short",
            "B9",
            "conservative",
            "coverage",
        )
    }
    for key in MODELS:

        def objective(r, key=key):
            return score(r, key)

        out[key] = best(group, objective)
    out["weighted"] = best(group, weighted)
    out["lexicographic"] = best(
        group, lambda r: (r["coverage"], r["visible0"], r["visible1"], gain(r))
    )
    out["pareto"] = best(frontier(group, vector), weighted)
    out["worst"] = best([r for r in group if worst(r) >= 0], weighted)
    # Equally weighted two-question empirical lower-tail CVaR at alpha=0.5 equals the minimum.
    out["cvar50"] = best(group, lambda r: gain(r) + 0.15 * worst(r) - 0.02 * r["cost"])
    out["robust"] = best(
        group,
        lambda r: (
            gain(r) + 0.1 * min(diff(r, "fixed"), diff(r, "sparse")) - 0.02 * r["cost"]
        ),
    )
    out["risk"] = best(
        group,
        risk,
    )
    return out


def replay(data, predictions, source):
    old = {
        (r["family"], r["id"]): {k: float(r[k]) for k in ("direct", "staged")}
        for r in table(source / "gain-predictions.csv")
    }
    pred = {(p["family"], p["id"]): {k: p[k] for k in MODELS} for p in predictions}
    later = {(r["family"], r["id"]): r for r in data if r["eligible"] and r["role"]}
    ledger = []
    for (f,), group in grouped(
        [r for r in data if not r["role"] and r["eligible"]], ("family",)
    ).items():
        by_id = {r["id"]: r for r in group}
        selected = decide([{k: r[k] for k in CANDIDATES} for r in group], pred, old)
        for policy, r in selected.items():
            aux = later.get((f, r["id"]))
            gold = by_id[r["id"]]
            ledger.append(
                {
                    "family": f,
                    "policy": policy,
                    "id": r["id"],
                    "cost": r["cost"],
                    "edit": r["edit"],
                    "correct": gold["correct"],
                    "strict": gold["adopted"],
                    "secondary": aux["adopted"] if aux else None,
                    "regret": max(g["adopted"] for g in group) - gold["adopted"],
                }
            )
    summary = []
    for cohort in ("ALL", "F", "G"):
        sub = [r for r in ledger if cohort == "ALL" or r["family"].startswith(cohort)]
        for baseline in ("original", "cheap_layout"):
            base = {r["family"]: r for r in sub if r["policy"] == baseline}
            for (policy,), records in grouped(sub, ("policy",)).items():
                ds = {
                    r["family"]: [r["strict"] - base[r["family"]]["strict"]]
                    for r in records
                }
                secondary = [
                    r["secondary"] - base[r["family"]]["secondary"]
                    for r in records
                    if r["secondary"] is not None
                ]
                mid, lo, hi = interval(ds)
                summary.append(
                    {
                        "cohort": cohort,
                        "baseline": baseline,
                        "policy": policy,
                        "n": len(ds),
                        "strict": sum(r["strict"] for r in records),
                        "edits": sum(r["edit"] for r in records),
                        "mean_cost": float(np.mean([r["cost"] for r in records])),
                        "win": sum(d == [1] for d in ds.values()),
                        "loss": sum(d == [-1] for d in ds.values()),
                        "delta": mid,
                        "lo": lo,
                        "hi": hi,
                        "regret": sum(r["regret"] for r in records),
                        "secondary_n": len(secondary),
                        "secondary_win": secondary.count(1),
                        "secondary_loss": secondary.count(-1),
                    }
                )
    return ledger, summary


def run(source: Path, out: Path):
    data = observations(source)
    rows = [r for r in data if r["eligible"] and not r["role"]]
    out.mkdir(parents=True, exist_ok=True)
    predictions = []
    fits = []
    for fold in range(5):
        p, m = predict_fold(rows, fold)
        predictions.extend(p)
        fits.extend(m)
    scores, calibration, pr = metrics(predictions)
    ledger, results = replay(data, predictions, source)
    paired, discrimination = contrast(rows, predictions, MODELS)
    families = sorted({r["family"] for r in rows})
    splits = [
        {"family": f, "fold": k, "partition": partition(f, k)}
        for f in families
        for k in range(5)
    ]
    for name, data_rows in (
        ("predictions", predictions),
        ("increments", paired),
        ("discrimination", discrimination),
        ("uncertainty", uncertainty(rows, fits, partition)),
        ("splits", splits),
        ("fits", fits),
        ("scores", scores),
        ("calibration", calibration),
        ("pr", pr),
        ("decisions", ledger),
        ("value", results),
    ):
        write(out / f"gain-{name}.csv", data_rows)
    for model in ("ridge", "tree"):
        write(
            out / f"gain-{model}-predictions.csv",
            [
                {k: r[k] for k in ("family", "id", "fold", "label")}
                | {"prediction": r[model]}
                for r in predictions
            ],
        )
    summary = {
        "version": "BT004-C-v2",
        "families": len(families),
        "rows": len(rows),
        "production": False,
        "features": list(FEATURES)
        + ["operation:E06", "operation:seam", "operation:bind_block"],
        "endpoint": "historical strict citation, first question",
        "independent_validation": False,
        "models": [r for r in scores if r["cohort"] == "ALL"],
        "policy": [
            r for r in results if r["cohort"] == "ALL" and r["baseline"] == "original"
        ],
        "audit": audit(source, data, out),
        "sampling": sample_cost(data, out),
    }
    lifecycle(source, out)
    save(out / "gain-summary.json", summary)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    print(json.dumps(run(args.source, args.output), ensure_ascii=False))
