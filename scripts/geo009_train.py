"""Development-only grouped leave-one-family-out comparison on observed E/O pairs."""

import argparse
from statistics import fmean

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from scripts.geo009_pairs import index, load, need, project, rows

FIELDS = [
    "chars",
    "paragraphs",
    "sentences",
    "digit_fraction",
    "question_chars",
    "overlap",
]


def design(row, op):
    x = [float(row[z]) for z in FIELDS]
    e = int(op == "E")
    return [*x, e, *(e * t for t in x)]


def predict(x, y, test):
    if len(set(y)) == 1:
        return "MEAN_ONLY", [fmean(y)] * len(test)
    model = make_pipeline(
        StandardScaler(), LogisticRegression(C=1, solver="lbfgs", max_iter=1000)
    )
    model.fit(x, y)
    return "L2", [round(float(p), 10) for p in model.predict_proba(test)[:, 1]]


def compare(data, features, cases, arm, label):
    output = []
    results = []

    def outcome(k, q, o):
        return int(data[k, q, arm, o][label])

    def grid(keys):
        return [(k, q, o) for k in keys for q in "12" for o in "OE"]

    def encode(entries):
        return [design(features[k, q], o) for k, q, o in entries]

    for test in cases:
        train = [k for k in cases if k != test]
        tr = grid(train)
        y = [outcome(*r) for r in tr]
        fit, p = predict(encode(tr), y, encode(grid([test])))
        delta = [round(p[i + 1] - p[i], 10) for i in (0, 2)]
        best = sum(y[1::2]) > sum(y[::2])
        rule = float(data[test, "1", arm, "E"]["rule_score"]) > 0
        weights = {
            "original": 0,
            "fixed_E": 1,
            "uniform": 0.5,
            "train_best": int(best),
            "rule": int(rule),
            "learned": int(sum(delta) > 0),
        }
        observed = [outcome(test, q, "E") - outcome(test, q, "O") for q in "12"]
        for i, q in enumerate("12"):
            output.append(
                {
                    "arm": arm,
                    "label": label,
                    "family": test,
                    "q": q,
                    "train": "|".join(train),
                    "fit": fit,
                    "positive": sum(y),
                    "negative": len(y) - sum(y),
                    "p_O": p[2 * i],
                    "p_E": p[2 * i + 1],
                    "gain": delta[i],
                    "actual": observed[i],
                    "choice": "OE"[weights["learned"]],
                    "realized": weights["learned"] * observed[i],
                    "best": "OE"[int(best)],
                    "rule": "OE"[int(rule)],
                }
            )
        results.append((weights, observed, delta))
    policies = {}
    for name in results[0][0]:
        gains = [w[name] * fmean(y) for w, y, _ in results]
        policies[name] = {
            "pp": 100 * fmean(gains),
            "any_harm": fmean(w[name] * (min(y) < 0) for w, y, _ in results),
            "up": sum(t > 0 for t in gains),
            "down": sum(t < 0 for t in gains),
            "flat": gains.count(0),
        }
    errors = {}
    for estimator in ("model", "zero"):
        resid = [
            [u - (v if estimator == "model" else 0) for u, v in zip(y, d, strict=True)]
            for _, y, d in results
        ]
        errors[estimator] = [
            round(fmean(abs(fmean(r)) for r in resid), 10),
            round(fmean(abs(t) for r in resid for t in r), 10),
        ]
    return output, {
        "policies": policies,
        "mae_family_question": errors,
        "mean_prediction": round(fmean(fmean(d) for _, _, d in results), 10),
    }


def review(write=False):
    ids, offers, data = load()
    cases = [k for k in ids[:120] if offers[k, "E"]["eligible"] == "1"]
    features = index(rows("features.csv"), ["family", "q"])
    need(
        len(cases) == 2 and set(features) == {(k, q) for k in cases for q in "12"},
        "unexpected development support",
    )
    out = []
    stats = {}
    for arm in "AB":
        for label in ("strict", "id_strict"):
            entries, report = compare(data, features, cases, arm, label)
            out.extend(entries)
            stats[arm + "_" + label] = report
    project("oof.csv", out, write)
    project("training.json", stats, write)
    print("B exploratory", stats["B_id_strict"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--export", action="store_true")
    review(parser.parse_args().export)
