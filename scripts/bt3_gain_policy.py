"""BT003-10. Historical shadow comparison with held-out family predictions."""

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import mean

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.preprocessing import StandardScaler

from scripts.bt2_rank_audit import write
from scripts.bt3_gain_stats import delta, grouped, interval, observations, verify

STAGES = ("packed_target", "joint", "correct", "adopted")
COLUMNS = (
    "length",
    "paragraphs",
    "visible_mean",
    "visible_min",
    "fixed",
    "sparse",
    "coverage",
    "cost",
)


def feature_vector(row):
    """Explicit decision-time allowlist. Future answers and scoring fields are excluded."""
    return [row[k] for k in COLUMNS] + [
        int(row["operation"] == op) for op in ("E06", "seam", "bind_block")
    ]


def estimator(x, y, weights, train, test):
    if len(np.unique(y[train])) < 2:
        return np.full(
            test.sum(),
            (np.dot(weights[train], y[train]) + 1) / (weights[train].sum() + 2),
        )
    scaler = StandardScaler().fit(x[train], sample_weight=weights[train])
    model = LogisticRegression(max_iter=500, C=0.2)
    model.fit(scaler.transform(x[train]), y[train], sample_weight=weights[train])
    return model.predict_proba(scaler.transform(x[test]))[:, 1]


def crossfit(rows):
    """Train on historical first outcomes only. Keep every family in a single fold."""
    if any(r["role"] != 0 or not r["eligible"] for r in rows):
        raise ValueError("only first outcomes from the qualified pool are valid")
    x = np.asarray([feature_vector(r) for r in rows])
    count = Counter(r["family"] for r in rows)
    weights = np.asarray([1 / count[r["family"]] for r in rows])
    folds = np.asarray([int(r["family"][1:]) % 5 for r in rows])
    strict = np.asarray([r["adopted"] for r in rows])
    nested = np.logical_and.accumulate(
        [[bool(r[k]) for r in rows] for k in STAGES], axis=0
    )
    if not np.array_equal(nested[-1], strict):
        raise ValueError("observed strict endpoint violates necessary nested events")
    pred = {}
    for fold in range(5):
        test = folds == fold
        train = ~test
        yhat = estimator(x, strict, weights, train, test)
        chain = {}
        mask = train.copy()
        for k, y in zip(STAGES, nested, strict=True):
            chain[k] = estimator(x, y.astype(int), weights, mask, test)
            mask &= y
        for j, i in enumerate(np.flatnonzero(test)):
            r = rows[i]
            prior = float(np.average(strict[train], weights=weights[train]))
            stages = {"p_" + k: float(v[j]) for k, v in chain.items()}
            pred[r["family"], r["id"]] = dict(
                family=r["family"],
                id=r["id"],
                fold=fold,
                direct=float(yhat[j]),
                staged=float(np.prod(list(stages.values()))),
                prior=prior,
                **stages,
            )
    return pred


def calibration(rows, pred):
    scores = []
    bins = []
    for cohort in ("ALL", "F", "G"):
        sub = [r for r in rows if cohort == "ALL" or r["family"].startswith(cohort)]
        for name in ("prior", "direct", "staged"):
            y = np.asarray([r["adopted"] for r in sub])
            x = np.asarray([pred[r["family"], r["id"]][name] for r in sub])
            scores.append(
                {
                    "cohort": cohort,
                    "model": name,
                    "n": len(x),
                    "positive": int(y.sum()),
                    "auroc": float(roc_auc_score(y, x)),
                    "auprc": float(average_precision_score(y, x)),
                    "brier": float(np.mean((x - y) ** 2)),
                }
            )
            for j in range(10):
                selected = np.minimum(9, np.floor(x * 10)) == j
                bins.append(
                    {
                        "cohort": cohort,
                        "model": name,
                        "bin": j,
                        "n": int(selected.sum()),
                        "probability": float(x[selected].mean())
                        if selected.any()
                        else None,
                        "rate": float(y[selected].mean()) if selected.any() else None,
                    }
                )
    return scores, bins


def select(group, pred):
    """Return only choices from the hard-qualified historical pool, excluding outcome oracle."""
    if (
        not group
        or any(not r["eligible"] for r in group)
        or len({r["family"] for r in group}) != 1
    ):
        raise ValueError("mixed or ineligible pool")
    (a,) = [r for r in group if not r["edit"]]
    short = [r for r in group if r["operation"] == "E06"]

    layouts = [r for r in group if r["operation"] in {"seam", "bind_block"}]

    def change(r, k):
        return delta(a, r, k)

    def worst(r):
        return min(change(r, "visible0"), change(r, "visible1"))

    def prob(r, k):
        return pred[r["family"], r["id"]][k]

    def best(fun):
        return max(group, key=lambda r: (fun(r), -r["cost"], -r["edit"]))

    def lower(r):
        ds = [prob(r, k) - prob(a, k) for k in ("direct", "staged")]
        return (
            min(ds) - abs(ds[0] - ds[1]) / 2 - 0.02 * r["cost"] + 0.1 * min(0, worst(r))
        )

    choices = {
        "original": a,
        "first_layout": next(iter(layouts), a),
        "cheap_layout": min(layouts, key=lambda r: r["cost"], default=a),
        "short_then_layout": next(
            iter(short), min(layouts, key=lambda r: r["cost"], default=a)
        ),
        "safe_short": next(iter(short), a),
        "cheapest_short": min(short, key=lambda r: r["cost"], default=a),
        "mean": best(lambda r: r["visible_mean"]),
        "worst": best(lambda r: (worst(r), r["visible_mean"])),
        "coverage": best(lambda r: r["coverage"]),
        "consensus": best(lambda r: min(change(r, "fixed"), change(r, "sparse"))),
        "direct": best(lambda r: prob(r, "direct")),
        "staged": best(lambda r: prob(r, "staged")),
        "conservative": best(lower),
    }
    for name in ("B8", "B9"):
        (row,) = [r for r in group if r[name]]
        choices[name] = row
    return choices


def policies(rows, first, pred):
    later = {
        (r["family"], r["id"]): r for r in rows if r["eligible"] and r["role"] == 1
    }
    ledger = []
    for (family,), group in grouped(first, ("family",)).items():
        choice = select(group, pred)
        # Only this post-hoc upper bound sees any current-family endpoint.
        choice["oracle_first"] = max(
            group, key=lambda r: (r["adopted"], -r["cost"], -r["edit"])
        )
        for label, r in choice.items():
            aux = later.get((family, r["id"]))
            ledger.append(
                {
                    "family": family,
                    "policy": label,
                    "id": r["id"],
                    "operation": r["operation"],
                    "edit": r["edit"],
                    "cost": r["cost"],
                    "correct": r["correct"],
                    "adopted": r["adopted"],
                    "secondary": aux["adopted"] if aux else None,
                }
            )
    summary = []
    for cohort in ("ALL", "F", "G"):
        subset = [
            r for r in ledger if cohort == "ALL" or r["family"].startswith(cohort)
        ]
        base = {r["family"]: r for r in subset if r["policy"] == "original"}
        for (label,), sub in grouped(subset, ("policy",)).items():
            ds = [delta(base[r["family"]], r, "adopted") for r in sub]
            secondary = [
                delta(base[r["family"]], r, "secondary")
                for r in sub
                if r["secondary"] is not None
            ]
            mid, lo, hi = interval(
                {r["family"]: [d] for r, d in zip(sub, ds, strict=True)}
            )
            summary.append(
                {
                    "cohort": cohort,
                    "policy": label,
                    "n": len(ds),
                    "edits": sum(r["edit"] for r in sub),
                    "cost": mean(r["cost"] for r in sub),
                    "correct": sum(r["correct"] for r in sub),
                    "strict": sum(r["adopted"] for r in sub),
                    "win": ds.count(1),
                    "loss": ds.count(-1),
                    "tie": ds.count(0),
                    "delta": mid,
                    "lo": lo,
                    "hi": hi,
                    "secondary_n": len(secondary),
                    "secondary_up": secondary.count(1),
                    "secondary_down": secondary.count(-1),
                }
            )
    return ledger, summary


def compare_layout(ledger):
    """Sensitivity check added after seeing OOF results. Not a registered superiority test."""
    rows = []
    for cohort in ("ALL", "F", "G"):
        subset = [
            r for r in ledger if cohort == "ALL" or r["family"].startswith(cohort)
        ]
        base = {r["family"]: r for r in subset if r["policy"] == "cheap_layout"}
        for (label,), group in grouped(subset, ("policy",)).items():
            if label in {"oracle_first", "cheap_layout"}:
                continue
            diffs = {
                r["family"]: [r["adopted"] - base[r["family"]]["adopted"]]
                for r in group
            }
            points = [d[0] for d in diffs.values()]
            mid, lo, hi = interval(diffs)
            rows.append(
                {
                    "cohort": cohort,
                    "policy": label,
                    "n": len(group),
                    "same_edit": sum(r["id"] == base[r["family"]]["id"] for r in group),
                    "win": points.count(1),
                    "loss": points.count(-1),
                    "tie": points.count(0),
                    "delta": mid,
                    "lo": lo,
                    "hi": hi,
                }
            )
    return rows


def compute(public):
    rows = observations(public)
    first = [r for r in rows if r["eligible"] and not r["role"]]
    pred = crossfit(first)
    scores, bins = calibration(first, pred)
    ledger, summary = policies(rows, first, pred)
    return {
        "predictions": list(pred.values()),
        "calibration": bins,
        "scores": scores,
        "selection": ledger,
        "performance": summary,
        "layout-comparison": compare_layout(ledger),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "verify"))
    parser.add_argument("public", type=Path)
    args = parser.parse_args()
    if args.action == "build":
        for name, records in compute(args.public).items():
            write(args.public / ("gain-" + name + ".csv"), records)
    print(json.dumps(verify(args.public, compute)))
