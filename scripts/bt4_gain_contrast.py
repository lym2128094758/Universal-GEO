"""Same-pair historical gain discrimination and conditional training-family uncertainty."""

from collections import Counter

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.preprocessing import StandardScaler

from scripts.bt3_gain_policy import feature_vector
from scripts.bt3_gain_stats import pairs, sign


def contrast(rows, pred, models):
    lookup = {(r["family"], r["id"]): r for r in pred}
    ledger = []
    for a, b in pairs(rows):
        family = a["family"]
        p = lookup[family, a["id"]]
        q = lookup[family, b["id"]]
        if p["fold"] != q["fold"]:
            raise ValueError("paired predictions must share a held-out fold")
        ledger.append(
            {
                "family": family,
                "id": b["id"],
                "strict_delta": b["adopted"] - a["adopted"],
                "visible_mean": b["visible_mean"] - a["visible_mean"],
                **{key: q[key] - p[key] for key in models},
            }
        )
    scores = []
    for cohort in ("ALL", "F", "G"):
        group = [r for r in ledger if cohort == "ALL" or r["family"].startswith(cohort)]
        y = np.array([r["strict_delta"] for r in group])
        for key in ("visible_mean", *models):
            p = np.array([r[key] for r in group])
            signs = np.array([sign(x) for x in p])
            scores.append(
                {
                    "cohort": cohort,
                    "model": key,
                    "n": len(group),
                    "up": int(sum(y > 0)),
                    "down": int(sum(y < 0)),
                    "same": int(sum(signs * y > 0)),
                    "opposite": int(sum(signs * y < 0)),
                    "changed_ties": int(sum((y != 0) & (signs == 0))),
                    "auroc_gain": roc_auc_score(y > 0, p),
                    "average_precision_gain": average_precision_score(y > 0, p),
                    "auroc_loss": roc_auc_score(y < 0, -p),
                    "average_precision_loss": average_precision_score(y < 0, -p),
                }
            )
    return ledger, scores


def uncertainty(rows, fits, partition, reps=200):
    result = []
    x = np.array([feature_vector(r) for r in rows], float)
    families = np.array([r["family"] for r in rows])
    y = np.array([r["adopted"] for r in rows])
    counts = Counter(families)
    for fit in fits:
        if fit["model"] != "ridge":
            continue
        fold = fit["fold"]
        rng = np.random.default_rng(41004 + fold)
        group = np.array([partition(f, fold) for f in families])
        train = group == "train"
        test = group == "test"
        train_ids, indices = np.unique(families[train], return_inverse=True)
        w = np.array([1 / counts[f] for f in families[train]])
        predictions = []
        for _ in range(reps):
            weights = (
                w
                * rng.multinomial(
                    len(train_ids), np.ones(len(train_ids)) / len(train_ids)
                )[indices]
            )
            scaler = StandardScaler().fit(x[train], sample_weight=weights)
            reg = Ridge(alpha=fit["chosen"]).fit(
                scaler.transform(x[train]), y[train], sample_weight=weights
            )
            raw = np.clip(reg.predict(scaler.transform(x[test])), 0, 1)
            logits = np.log(np.clip(raw, 1e-5, 1 - 1e-5) / np.clip(1 - raw, 1e-5, 1))
            predictions.append(
                1 / (1 + np.exp(-fit["intercept"] - fit["slope"] * logits))
            )
        pred = np.array(predictions)
        indices = np.flatnonzero(test)
        noop = {families[i]: j for j, i in enumerate(indices) if not rows[i]["edit"]}
        for j, i in enumerate(indices):
            ps = pred[:, j]
            ds = ps - pred[:, noop[families[i]]]
            low, high = np.quantile(ps, [0.025, 0.975])
            dl, dh = np.quantile(ds, [0.025, 0.975])
            result.append(
                {
                    "family": families[i],
                    "id": rows[i]["id"],
                    "fold": fold,
                    "resamples": reps,
                    "p_low": low,
                    "p_high": high,
                    "delta_low": dl,
                    "delta_high": dh,
                    "delta_positive": np.mean(ds > 0),
                }
            )
    return result
