"""Five-fold family-isolated strategy selection for 010B."""

import argparse
import csv
import json
from collections import defaultdict
from statistics import fmean

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from scripts.geo010b_run import OUT, frozen
from scripts.geo010b_score import score

FIELDS = ["question_chars", "used", "sources", "target_in"]


def design(row, arm):
    q = int(row["q"])
    x = [q, float(row["used"]), float(len(row["parts"])), float(bool(row["target"]))]
    one = [int(arm == a) for a in "BSN"]
    return x + one + [x[i] * one[j] for i in range(4) for j in range(3)]


def fit_predict(x, y, test):
    if len(set(y)) == 1:
        return "MEAN_ONLY", [fmean(y)] * len(test)
    model = make_pipeline(
        StandardScaler(), LogisticRegression(C=1, solver="lbfgs", max_iter=1000)
    )
    model.fit(x, y)
    return "L2", [round(float(v), 10) for v in model.predict_proba(test)[:, 1]]


def main(write=False):
    jobs = frozen()
    jobmap = {(j["family"], str(j["q"]), j["arm"]): j for j in jobs}
    rows = score(False)
    obs = {(r["family"], str(r["q"]), r["arm"]): r for r in rows}
    families = sorted(
        k
        for k in {r["family"] for r in rows}
        if all(
            (k, q, arm) in obs and obs[k, q, arm]["status"] == "complete"
            for q in "12"
            for arm in "BSN"
        )
    )
    records = []
    policies = defaultdict(list)
    for i, test in enumerate(families):
        train = [k for j, k in enumerate(families) if j % 5 != i % 5]
        test_rows = [(test, q, arm) for q in "12" for arm in "BSN"]
        train_rows = [(k, q, arm) for k in train for q in "12" for arm in "BSN"]
        x = [design(jobmap[z], z[2]) for z in train_rows]
        y = [int(obs[z]["strict"]) for z in train_rows]
        tx = [design(jobmap[z], z[2]) for z in test_rows]
        fit, pred = fit_predict(x, y, tx)
        by_arm = {}
        for n, arm in enumerate("BSN"):
            by_arm[arm] = fmean(pred[n + 3 * q] for q in range(2))
        actual = {
            arm: fmean(int(obs[test, q, arm]["strict"]) for q in "12") for arm in "BSN"
        }
        train_means = {
            arm: fmean(int(obs[k, q, arm]["strict"]) for k in train for q in "12")
            for arm in "BSN"
        }
        best = max("BSN", key=lambda a: (train_means[a], -"BSN".index(a)))
        rule = max(
            "BSN",
            key=lambda a: (
                fmean(int(bool(jobmap[test, q, a]["target"])) for q in "12"),
                fmean(len(jobmap[test, q, a]["parts"]) for q in "12"),
                -"BSN".index(a),
            ),
        )
        learned = max("BSN", key=lambda a: (by_arm[a], -"BSN".index(a)))
        row = {
            "family": test,
            "fold": i % 5,
            "train_families": "|".join(train),
            "fit": fit,
            "positive": sum(y),
            "negative": len(y) - sum(y),
            "p_B": round(by_arm["B"], 10),
            "p_S": round(by_arm["S"], 10),
            "p_N": round(by_arm["N"], 10),
            "actual_B": actual["B"],
            "actual_S": actual["S"],
            "actual_N": actual["N"],
            "choice": learned,
            "train_best": best,
            "rule": rule,
            "realized": round(actual[learned] - actual["B"], 10),
            "predicted_gain": round(by_arm[learned] - by_arm["B"], 10),
        }
        records.append(row)
        for name, arm in {
            "B": "B",
            "S": "S",
            "N": "N",
            "uniform": None,
            "train_best": best,
            "rule": rule,
            "learned": learned,
        }.items():
            gain = (
                0
                if arm == "B"
                else (
                    fmean(actual[a] for a in "BSN") - actual["B"]
                    if arm is None
                    else actual[arm] - actual["B"]
                )
            )
            policies[name].append(gain)
    report = {"families": len(families), "policies": {}}
    for name, values in policies.items():
        report["policies"][name] = {
            "pp": 100 * fmean(values),
            "positive": sum(v > 0 for v in values),
            "negative": sum(v < 0 for v in values),
            "zero": values.count(0),
        }
    pred_errors = [r["predicted_gain"] - r["realized"] for r in records]
    report["mae"] = {
        "learned": fmean(abs(x) for x in pred_errors),
        "zero": fmean(abs(r["realized"]) for r in records),
    }
    if write:
        with (OUT / "oof.csv").open("w", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, list(records[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(records)
        (OUT / "training.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf8"
        )
    print(report)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    main(p.parse_args().export)
