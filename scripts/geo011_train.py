"""Reproduce the registered 010B model from the sealed ledger, without inference."""

import argparse
import csv
import itertools
import json
import random
from collections import Counter
from pathlib import Path
from statistics import fmean

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1] / "research/results"
OUT = ROOT / "core-research011"
ARMS = "BSN"
FIELDS = (
    "q_len",
    "q_unique",
    "q_digits",
    "sources",
    "used",
    "first_cover",
    "all_cover",
    "first_len",
)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, strict=True))


def project(name, data, write=False):
    path = OUT / name
    if name.endswith(".json"):
        if write:
            path.write_text(
                json.dumps(data, indent=2, allow_nan=False) + "\n",
                encoding="utf8",
                newline="\n",
            )
        require(json.loads(path.read_text(encoding="utf8")) == data, name)
    else:
        if write:
            with path.open("w", encoding="utf8", newline="") as f:
                w = csv.DictWriter(f, list(data[0]), lineterminator="\n")
                w.writeheader()
                w.writerows(data)
        require(read(path) == [{k: str(v) for k, v in r.items()} for r in data], name)


def features(q, parts, used):
    pairs = set(itertools.pairwise(q))
    hits = [pairs.intersection(itertools.pairwise(text)) for text in parts]
    n = max(1, len(pairs))
    return dict(
        zip(
            FIELDS,
            [
                len(q),
                len(set(q)),
                sum(c.isdigit() for c in q) / len(q),
                len(parts),
                used,
                len(hits[0]) / n,
                len(set.union(*hits)) / n,
                len(parts[0]),
            ],
            strict=True,
        )
    )


def extract(write=False):
    from scripts.geo010b_run import frozen, panel

    docs = panel()
    jobs = frozen()
    rows = read(ROOT / "core-research010b/scores.csv")
    out = []
    for j, r in zip(jobs, rows, strict=True):
        require(
            j["key"] == r["request"]
            and all(str(j[a]) == r[a] for a in ("arm", "family", "q", "used")),
            "request",
        )
        q = docs[j["family"]]["questions"][j["q"] - 1]
        out.append(
            {k: r[k] for k in ("family", "q", "arm")}
            | features(q, list(j["parts"].values()), j["used"])
        )
    project("features.csv", out, write)


def vector(r):
    x = [float(r[n]) for n in FIELDS]
    one = [int(r["arm"] == a) for a in ARMS]
    return x + one + [v * z for v in x for z in one]


def fit(x, y, t):
    if len(set(y)) == 1:
        return "MEAN_ONLY", [fmean(y)] * len(t)
    model = make_pipeline(
        StandardScaler(), LogisticRegression(C=1, solver="lbfgs", max_iter=1000)
    )
    model.fit(x, y)
    return "L2", [round(float(v), 10) for v in model.predict_proba(t)[:, 1]]


def run(write=False):
    order = json.loads(
        (ROOT / "core-research009/lock.json").read_text(encoding="utf8")
    )["order"][:120]
    scores = read(ROOT / "core-research010b/scores.csv")
    table = read(OUT / "features.csv")
    grid = [(r["family"], q, a) for r in order for q in "12" for a in ARMS]
    for data in (scores, table):
        require([(r["family"], r["q"], r["arm"]) for r in data] == grid, "order")
    require(len({r["request"] for r in scores}) == 720, "request collision")
    labels = {
        k: int(r["strict"])
        for k, r in zip(grid, scores, strict=True)
        if r["status"] == "complete" and r["strict"] in ("0", "1")
    }
    x = dict(zip(grid, table, strict=True))
    folds = {r["family"]: (r["order"] - 1) % 5 for r in order}
    cases = [k for k in folds if all((k, q, a) in labels for q in "12" for a in ARMS)]
    require(len(cases) == 113, "support")
    pred = {}
    logs = []
    for f in range(5):
        tr = [z for z in grid if z[0] in cases and folds[z[0]] != f]
        te = [z for z in grid if z[0] in cases and folds[z[0]] == f]
        y = [labels[z] for z in tr]
        fitname, p = fit([vector(x[z]) for z in tr], y, [vector(x[z]) for z in te])
        pred.update(zip(te, p, strict=True))
        best = max(ARMS, key=lambda a, tr=tr: sum(labels[z] for z in tr if z[2] == a))
        logs.append(
            {
                "fold": f,
                "fit": fitname,
                "train": len(tr) // 6,
                "test": len(te) // 6,
                "positive": sum(y),
                "negative": len(y) - sum(y),
                "best": best,
            }
        )
    project("folds.csv", logs, write)
    records = []
    oof = []
    for k in cases:
        f = folds[k]
        record = {"family": k, "order": list(folds).index(k) + 1, "fold": f}
        for a in ARMS:
            record["p_" + a] = fmean(pred[k, q, a] for q in "12")
            record["y_" + a] = fmean(labels[k, q, a] for q in "12")
            record["cov_" + a] = fmean(float(x[k, q, a]["all_cover"]) for q in "12")
        record.update(
            learned=max(ARMS, key=lambda a, r=record: r["p_" + a]),
            rule=max(ARMS, key=lambda a, r=record: r["cov_" + a]),
            train_best=logs[f]["best"],
        )
        record["realized"] = record["y_" + record["learned"]] - record["y_B"]
        records.append(record)
        for q in "12":
            for a in ARMS:
                oof.append(
                    {
                        "family": k,
                        "q": q,
                        "arm": a,
                        "fold": f,
                        "prob": pred[k, q, a],
                        "strict": labels[k, q, a],
                        "gain": pred[k, q, a] - pred[k, q, "B"],
                        "actual": labels[k, q, a] - labels[k, q, "B"],
                    }
                )
    project("oof.csv", oof, write)
    project("decisions.csv", records, write)
    stats = {"families": len(cases), "policies": {}, "mae": {}}
    for name in (*ARMS, "uniform", "train_best", "rule", "learned"):
        values = []
        harms = []
        choices = []
        for r in records:
            k = r["family"]
            arms = ARMS if name == "uniform" else r.get(name, name)
            choices.append(arms)
            values.append(fmean(r["y_" + a] for a in arms) - r["y_B"])
            harms.append(
                fmean(
                    any(labels[k, q, a] < labels[k, q, "B"] for q in "12") for a in arms
                )
            )
        rng = random.Random(10107)
        boot = sorted(
            100 * fmean(rng.choices(values, k=len(values))) for _ in range(2000)
        )
        stats["policies"][name] = {
            "ci_pp": [boot[49], boot[1949]],
            "rate": fmean(r["y_B"] for r in records) + fmean(values),
            "pp": 100 * fmean(values),
            "up": sum(v > 0 for v in values),
            "down": sum(v < 0 for v in values),
            "flat": values.count(0),
            "any_harm": fmean(harms),
            "choices": dict(Counter(choices)),
        }
    for a in "SN":
        v = [r for r in oof if r["arm"] == a]
        stats["mae"][a] = {
            "family": fmean(
                abs(r["p_" + a] - r["p_B"] - (r["y_" + a] - r["y_B"])) for r in records
            ),
            "family_zero": fmean(abs(r["y_" + a] - r["y_B"]) for r in records),
            "question": fmean(abs(r["gain"] - r["actual"]) for r in v),
            "question_zero": fmean(abs(r["actual"]) for r in v),
        }
    project("training.json", stats, write)
    print(logs, stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    if args.local:
        extract(args.export)
    run(args.export)
