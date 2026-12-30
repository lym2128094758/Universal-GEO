"""Grouped, exploratory predictions. Never writes model weights or picks production actions."""

from collections import Counter, defaultdict
from statistics import fmean

from scripts.geo001_recount import HUB, require, rows, write
from scripts.geo006_audit import EXT, R2
from scripts.geo006_decide import UNKNOWN
from scripts.geo006_features import FOLDS, split
from scripts.review001_verify import IDS, checked
from scripts.run_geo001_round1 import save

ACTIONS = ("FOCUS", "MID", "GEO", "structured_summary", "conclusion_lead")
BASE = ("length", "paragraphs", "q_chars")
EDIT = ("edit", "length_change", "paragraph_change", "S0", "S5")
TASKS = {
    "answer_up": ("delta_match", 1),
    "strict_up": ("delta_strict", 1),
    "strict_down": ("delta_strict", -1),
    "gate_blocked": ("blocked", 1),
    "visible_harm": ("S4", -1),
    "retrieval_up": ("S3", 1),
}


def validate(data):
    ledger = checked(rows(HUB / "ledger.csv"))
    paired = {
        (x["family"], "P" + x["ordinal"]): x for x in rows(R2 / "paired_deltas.csv")
    }
    keys = set()
    sources = set()
    for x in data:
        k = x["family"]
        key = k, x["body"]
        require(
            k in IDS
            and key not in keys
            and x["action"] in ACTIONS
            and split(k) == int(x["fold"])
            and x["platform"] == "GE-02"
            and x["question"] == "3"
            and int(x["edit"]) > 0,
            "group leakage or duplicate",
        )
        keys.add(key)
        ref = x["ref"]
        require((k, ref) not in sources, "duplicate reference")
        sources.add((k, ref))
        if ref.startswith("P"):
            y = paired.pop((k, ref))
            require(
                x["action"] == y["method"]
                and x["delta_strict"] == y["strict"]
                and x["delta_match"] == y["answer_match"]
                and x["blocked"] == UNKNOWN,
                "new label drift",
            )
        else:
            y = ledger[k, ref, "raw"]
            base = ledger[k, "ORIGINAL", "raw"]
            require(
                ref == x["action"]
                and y["changed"] == "1"
                and int(x["blocked"]) == int(y["state"] == "HARD_BLOCK"),
                "unexecuted",
            )
            for name, label in (("delta_match", "correct"), ("delta_strict", "strict")):
                expected = (
                    str(int(y[label]) - int(base[label]))
                    if y[label] and base[label]
                    else UNKNOWN
                )
                require(expected == x[name], "wrong label")
    require(
        not paired and len(keys) == 420 and {k for k, _ in keys} == set(IDS), "cohort"
    )


def features(x, pre=False):
    return [float(x[n]) for n in (BASE if pre else BASE + EDIT)] + [
        int(x["action"] == a) for a in ACTIONS
    ]


def binary(data, task):
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.tree import DecisionTreeClassifier

    col, positive = TASKS[task]
    observed = [r for r in data if r[col] != UNKNOWN]
    y = [
        int(int(r[col]) > 0 if task == "retrieval_up" else int(r[col]) == positive)
        for r in observed
    ]
    n = sum(y)
    summary = {
        "task": task,
        "observed": len(y),
        "missing": len(data) - len(y),
        "events": n,
        "event_families": len(
            {r["family"] for r, t in zip(observed, y, strict=True) if t}
        ),
        "families": len({r["family"] for r in observed}),
    }
    if summary["event_families"] < FOLDS:
        return summary | {"status": "INSUFFICIENT_FAMILIES"}, []
    result = []
    for fold in range(FOLDS):
        train = [i for i, r in enumerate(observed) if int(r["fold"]) != fold]
        test = [i for i, r in enumerate(observed) if int(r["fold"]) == fold]
        require(
            not {observed[i]["family"] for i in train}
            & {observed[i]["family"] for i in test},
            "family overlap",
        )
        z = [y[i] for i in train]
        require(len(set(z)) == 2, "one class")
        prior = defaultdict(list)
        for i in train:
            prior[observed[i]["action"]].append(y[i])
        methods = {
            "logit": make_pipeline(
                StandardScaler(), LogisticRegression(C=0.25, max_iter=500)
            ),
            "tree": DecisionTreeClassifier(
                max_depth=2, min_samples_leaf=20, random_state=61207
            ),
        }
        preds = {}
        for name, model in methods.items():
            model.fit(np.array([features(observed[i]) for i in train]), z)
            preds[name] = model.predict_proba([features(observed[i]) for i in test])[
                :, 1
            ]
        for j, i in enumerate(test):
            r = observed[i]
            sample = prior[r["action"]]
            result.append(
                {
                    "family": r["family"],
                    "body": r["body"],
                    "action": r["action"],
                    "fold": fold,
                    "task": task,
                    "actual": y[i],
                    "zero": 0,
                    "mean": round(fmean(z), 10),
                    "beta": round((1 + sum(sample)) / (2 + len(sample)), 10),
                    **{m: round(float(arr[j]), 10) for m, arr in preds.items()},
                }
            )
    return summary | {"status": "EXPLORATORY"}, result


def evaluate(task, preds):
    from sklearn.metrics import average_precision_score, roc_auc_score

    out = []
    for m in ("zero", "mean", "beta", "logit", "tree"):
        errors = defaultdict(list)
        y = []
        p = []
        for row in preds:
            t, v = int(row["actual"]), float(row[m])
            y.append(t)
            p.append(v)
            errors[row["family"]].append((t - v) ** 2)
        out.append(
            {
                "task": task,
                "model": m,
                "n": len(y),
                "events": sum(y),
                "brier": round(
                    fmean((u - v) ** 2 for u, v in zip(y, p, strict=True)), 8
                ),
                "family_brier": round(fmean(fmean(e) for e in errors.values()), 8),
                "auroc": round(float(roc_auc_score(y, p)), 8),
                "average_precision": round(float(average_precision_score(y, p)), 8),
            }
        )
    return out


def costs(data):
    from statistics import median

    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    result = []
    for f in range(FOLDS):
        train = [r for r in data if int(r["fold"]) != f]
        test = [r for r in data if int(r["fold"]) == f]
        model = make_pipeline(StandardScaler(), Ridge(alpha=10))
        model.fit([features(r, True) for r in train], [int(r["edit"]) for r in train])
        for r, y in zip(
            test, model.predict([features(r, True) for r in test]), strict=True
        ):
            ref = [int(x["edit"]) for x in train if x["action"] == r["action"]]
            result.append(
                {
                    "family": r["family"],
                    "body": r["body"],
                    "fold": f,
                    "action": r["action"],
                    "observed": int(r["edit"]),
                    "action_median": median(ref) if ref else UNKNOWN,
                    "ridge": round(max(float(y), 0), 5),
                }
            )
    common = [r for r in result if r["action_median"] != UNKNOWN]
    return result, {
        "common": len(common),
        "unseen_action": len(result) - len(common),
        **{
            m: round(fmean(abs(r["observed"] - r[m]) for r in common), 5)
            for m in ("action_median", "ridge")
        },
    }


def policies(data, preds, table):
    # Diagnostic choices within the frozen qualified set, with abstention at zero.
    by = {(r["family"], r["body"], r["task"]): r for r in preds}
    offers = {(r["family"], r["ordinal"]): r for r in table if r["shadow"] == "1"}
    group = defaultdict(list)
    for r in data:
        k = r["family"]
        if r["ref"].startswith("P"):
            ref = r["ref"][1:]
        elif r["ref"] == "FOCUS":
            ref = next(
                (
                    n
                    for (a, n), x in offers.items()
                    if a == k and x["method"] == "FOCUS"
                ),
                None,
            )
        else:
            continue
        if (k, ref) in offers:
            group[k].append((r, offers[k, ref]))
    require(sum(map(len, group.values())) == len(offers), "coverage")
    # For unobserved outcomes there is no OOF row. Never let that influence selection.
    # Fit the same model using training folds and score the entire eligible pool.
    from math import sqrt

    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    output = []
    for fold in range(FOLDS):
        train = [
            r for r in data if int(r["fold"]) != fold and r["delta_strict"] != UNKNOWN
        ]
        models = []
        for target in (1, -1):
            model = make_pipeline(
                StandardScaler(), LogisticRegression(C=0.25, max_iter=500)
            )
            model.fit(
                [features(r) for r in train],
                [int(int(r["delta_strict"]) == target) for r in train],
            )
            models.append(model)
        for k in IDS:
            if split(k) != fold:
                continue
            options = group[k]
            for method in (
                "original",
                "fixed_focus",
                "short_fallback",
                "S0",
                "visible",
                "mean",
                "logit",
                "conservative",
            ):
                ranked = []
                for r, offer in options:
                    train_arm = [
                        int(x["delta_strict"])
                        for x in train
                        if x["action"] == r["action"]
                    ]
                    avg = fmean(train_arm) if train_arm else None
                    up, down = [
                        float(m.predict_proba([features(r)])[0, 1]) for m in models
                    ]
                    if (k, r["body"], "strict_up") in by:
                        require(
                            abs(up - by[k, r["body"], "strict_up"]["logit"]) < 1e-7,
                            "fold inconsistency",
                        )
                    val = {
                        "original": 0,
                        "fixed_focus": int(r["action"] == "FOCUS"),
                        "short_fallback": 0,
                        "S0": float(r["S0"]),
                        "visible": None
                        if offer["score"] == UNKNOWN
                        else float(offer["score"]),
                        "mean": avg,
                        "logit": up - down,
                        "conservative": avg - sqrt(2 * 3 / len(train_arm))
                        if train_arm
                        else None,
                    }[method]
                    if val is not None and val > 0:
                        ranked.append((-val, int(r["edit"]), int(offer["ordinal"]), r))
                best = min(ranked)[-1] if ranked else None
                output.append(
                    {
                        "family": k,
                        "policy": method,
                        "selected": best["ref"] if best else "ORIGINAL",
                        "changed": int(best is not None),
                        "delta_strict": best["delta_strict"] if best else "IDENTITY",
                    }
                )
    return output


def gaps(data):
    # Count families, not repeated attempts, for an illustrative collection floor.
    for action in ACTIONS:
        group = [r for r in data if r["action"] == action]
        counts = {
            label: len({r["family"] for r in group if r["delta_strict"] == value})
            for label, value in (
                ("up", "1"),
                ("down", "-1"),
                ("flat", "0"),
                ("missing", UNKNOWN),
            )
        }
        yield {
            "action": action,
            "rows": len(group),
            "families": len({r["family"] for r in group}),
            **counts,
            "to_20_up": max(0, 20 - counts["up"]),
            "to_20_down": max(0, 20 - counts["down"]),
        }


def run(data):
    validate(data)
    census = []
    preds = []
    metrics = []
    for task in TASKS:
        count, result = binary(data, task)
        census.append(count)
        if result:
            preds += result
            metrics += evaluate(task, result)
    cost, mae = costs(data)
    from scripts.geo006_recheck import run as rechecked

    policy = policies(data, preds, rechecked())
    diagnostic = policies(data, preds, rows(R2 / "offers.csv"))
    values = {
        m: Counter(x["delta_strict"] for x in policy if x["policy"] == m)
        for m in sorted({x["policy"] for x in policy})
    }
    return {
        "task_counts.csv": census,
        "gaps.csv": list(gaps(data)),
        "predictions.csv": preds,
        "metrics.csv": metrics,
        "costs.csv": cost,
        "policies.csv": policy,
        "preaudit_policies.csv": diagnostic,
        "prediction_summary.json": {
            "cost_mae": mae,
            "actions": Counter(x["action"] for x in data),
            "policies": values,
            "preaudit": {
                m: Counter(x["delta_strict"] for x in diagnostic if x["policy"] == m)
                for m in values
            },
            "features": [*BASE, *EDIT, "action"],
            "fold_sizes": Counter(str(split(k)) for k in IDS),
        },
    }


if __name__ == "__main__":
    for name, items in run(rows(EXT / "learning.csv")).items():
        (save if name.endswith(".json") else write)(EXT / name, items)
    print(items)
