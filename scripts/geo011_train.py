"""010B corrected preregistered five-fold training, no target features."""

import argparse
import csv
import itertools
import json
from collections import defaultdict
from pathlib import Path
from statistics import fmean

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from scripts.geo010b_run import OUT, frozen
from scripts.geo010b_score import score


def features(j):
    p = json.loads(j["prompt"][j["prompt"].index("{") :])
    q = p["问题"]
    parts = list(j["parts"].values())
    pairs = set(itertools.pairwise(q))
    visible = "".join(parts)
    overlap = len(pairs & set(itertools.pairwise(visible))) / max(1, len(pairs))
    x = [
        len(q),
        sum(len(s) for s in parts),
        sum(c.isdigit() for c in visible) / max(1, len(visible)),
        len(parts),
        j["used"],
        len(parts[0]),
        len(visible),
    ]
    x += [overlap]
    a = [int(j["arm"] == z) for z in "BSN"]
    return x + a + [v * a[i] for v in x for i in range(3)]


def fit(x, y, t):
    if len(set(y)) == 1:
        return "MEAN_ONLY", [fmean(y)] * len(t)
    m = make_pipeline(
        StandardScaler(), LogisticRegression(C=1, solver="lbfgs", max_iter=1000)
    )
    m.fit(x, y)
    return "L2", [round(float(v), 10) for v in m.predict_proba(t)[:, 1]]


def main(write=False):
    jobs = frozen()
    rows = score(False)
    obs = {(r["family"], str(r["q"]), r["arm"]): r for r in rows}
    jm = {(j["family"], str(j["q"]), j["arm"]): j for j in jobs}
    order = json.loads(Path("E:/GEO_Workspace/outputs/geo010b/matrix.json").read_text())
    families = []
    for j in order:
        if j["family"] not in families and all(
            (j["family"], q, a) in obs
            and obs[j["family"], q, a]["status"] == "complete"
            for q in "12"
            for a in "BSN"
        ):
            families.append(j["family"])
    rec = []
    pol = defaultdict(list)
    for i, test in enumerate(families):
        train = [k for n, k in enumerate(families) if n % 5 != i % 5]
        tr = [(k, q, a) for k in train for q in "12" for a in "BSN"]
        te = [(test, q, a) for q in "12" for a in "BSN"]
        fitname, p = fit(
            [features(jm[z]) for z in tr],
            [int(obs[z]["strict"]) for z in tr],
            [features(jm[z]) for z in te],
        )
        pred = {a: fmean(p[n + 3 * q] for q in range(2)) for n, a in enumerate("BSN")}
        actual = {a: fmean(int(obs[test, q, a]["strict"]) for q in "12") for a in "BSN"}
        means = {
            a: fmean(int(obs[k, q, a]["strict"]) for k in train for q in "12")
            for a in "BSN"
        }
        best = max("BSN", key=lambda a: (means[a], -"BSN".index(a)))
        learn = max("BSN", key=lambda a: (pred[a], -"BSN".index(a)))
        rec.append(
            {
                "family": test,
                "fold": i % 5,
                "fit": fitname,
                "train": "|".join(train),
                "p_B": pred["B"],
                "p_S": pred["S"],
                "p_N": pred["N"],
                "actual_B": actual["B"],
                "actual_S": actual["S"],
                "actual_N": actual["N"],
                "choice": learn,
                "train_best": best,
                "realized": actual[learn] - actual["B"],
                "predicted_gain": pred[learn] - pred["B"],
            }
        )
        for name, a in {
            "B": "B",
            "S": "S",
            "N": "N",
            "uniform": None,
            "train_best": best,
            "learned": learn,
        }.items():
            pol[name].append(
                (fmean(actual.values()) - actual["B"])
                if a is None
                else actual[a] - actual["B"]
            )
    report = {
        "families": len(families),
        "policies": {
            n: {
                "pp": 100 * fmean(v),
                "positive": sum(x > 0 for x in v),
                "negative": sum(x < 0 for x in v),
                "zero": v.count(0),
            }
            for n, v in pol.items()
        },
        "mae": {
            "learned": fmean(abs(r["predicted_gain"] - r["realized"]) for r in rec),
            "zero": fmean(abs(r["realized"]) for r in rec),
        },
    }
    if write:
        with (OUT / "oof_corrected.csv").open("w", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, list(rec[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rec)
        (OUT / "training_corrected.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf8"
        )
    print(report)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    main(p.parse_args().export)
