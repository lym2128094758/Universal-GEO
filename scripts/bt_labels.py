"""Grouped reward regressions, information diagnostics and label permutation controls."""

import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from geo.studio.engine_shadow import features
from scripts.bt_history import ROOT, table
from scripts.bt_infer import peers, search
from scripts.core002_pool import contributions
from scripts.engine_v2_width import write
from scripts.engine_v3_models import run, snapshot
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash


def features_only(t, qs, v, a):
    return [
        *features(t, qs, v, "A3" if a == "A3" else "A6"),
        *[int(a == "A3"), 0, 0, int(a == "A0")],
        mean(contributions(v, qs)),
        min(contributions(v, qs)),
    ]


def train(base, out):
    old = next(base.glob("GEO-ENGINE-V3/14_*"))
    rows, _ = snapshot(old)
    run(old, out / "refit")
    for f in ("metrics.csv", "oof.csv", "ranking.csv", "calibration.csv"):
        assert file_hash(out / "refit" / f) == file_hash(
            next(base.glob("GEO-ENGINE-V3/15_*/" + f))
        )
    legacy = table(ROOT / "engine-v2-c/oof.csv")
    assert len(legacy) == 139 and sum(float(r["y"]) == 0 for r in legacy) == 109
    hist = table(ROOT / "engine-v3-c/history.csv")
    print(
        "history",
        [(x, sum(int(r[x]) for r in hist)) for x in ["rows", "zero", "pos", "neg"]],
        flush=True,
    )
    rng = np.random.default_rng(18501)
    x = np.array([r["x"] for r in rows])
    group = np.array([r["family"] for r in rows])
    y = np.array([r["y"] for r in rows])
    folds = list(GroupKFold(5).split(x, groups=group))
    # No request, family ID, score or outcome fields are features.
    assert x.shape == (591, 20) and all(
        not np.array_equal(x[:, i], y) for i in range(20)
    )
    designs = {
        "pre": [2, 3, 4, 5, 6, 7, 8, 11, 14, 15, 16, 17],
        "post": list(range(18)),
        "design_retrieval": list(range(20)),
        "without_method": [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 18, 19],
        "method": [0, 1, 14, 15, 16, 17],
    }
    report = []
    for name, cols in designs.items():
        for size in [24, 48, 72, 96] if name == "design_retrieval" else [96]:
            for rep in range(21 if name == "design_retrieval" and size == 96 else 1):
                pred = np.zeros(len(rows))
                for tr, te in folds:
                    assert not set(group[tr]) & set(group[te])
                    ids = sorted(set(group[tr]))
                    keep = np.random.default_rng(18501).permutation(ids)[:size]
                    fit = tr[np.isin(group[tr], keep)]
                    target = y[fit].copy()
                    if rep:
                        target = rng.permutation(target)
                    model = make_pipeline(StandardScaler(), Ridge(alpha=12)).fit(
                        x[fit][:, cols], target
                    )
                    pred[te] = model.predict(x[te][:, cols])
                valid = np.array([r["arm"] != "A0" for r in rows])
                report.append(
                    {
                        "features": name,
                        "train_families": size,
                        "permutation": rep,
                        "n": int(valid.sum()),
                        "mae": float(np.abs(pred[valid] - y[valid]).mean()),
                        "direction": float(
                            (np.sign(pred[valid]) == np.sign(y[valid])).mean()
                        ),
                        "nonzero_mae": float(np.abs(pred[y != 0] - y[y != 0]).mean()),
                    }
                )
    write(out / "learning.csv", report)
    print(report[:6], flush=True)
    v2 = next(base.glob("GEO-ENGINE-V2/10_*"))
    docs = [d for d in read(v2 / "sealed/design.json") if d["id"] in set(group)]
    labels = read(v2 / "sealed/hidden-local.json")
    by = defaultdict(list)
    for row in rows:
        by[row["family"]].append(row)
    diag = []
    for d in docs:
        k = d["id"]
        items = read(old / "dev" / (k + ".json"))["items"]
        b = next(z for z in by[k] if z["arm"] == "A0")
        ref = labels[k]["hidden"][0]
        for z in by[k]:
            if z["arm"] == "A0":
                continue
            v = items[z["arm"]]["text"]
            assert v != d["text"]
            reason = (
                "parse_missing"
                if not (b["parsed"] and z["parsed"])
                else "same_prompt"
                if z["request"] == b["request"]
                else "offsetting"
                if z["y"] == 0 and z["correct"] != b["correct"]
                else "score_tie"
                if z["y"] == 0
                else "gain"
                if z["y"] > 0
                else "loss"
            )
            delta = {
                "family": k,
                "arm": z["arm"],
                "y": z["y"],
                "reason": reason,
                "fact_in_article": int(ref["fact"] in d["text"]),
                "same_prompt": int(z["request"] == b["request"]),
                "hit_change": z["hit"] - b["hit"],
                "dc": z["correct"] - b["correct"],
                "da": z["strict"] - b["strict"],
            }
            for budget in (120, 256, 512):

                def desc(t, budget=budget, ref=ref, d=d):
                    snap = search(t, peers(d, docs), ref, budget)
                    return next(
                        (
                            int(j)
                            for j, v in snap["parts"].items()
                            if snap["roles"][j].startswith("T") and ref["fact"] in v
                        ),
                        0,
                    )

                before, after = desc(d["text"]), desc(v)
                delta["rank" + str(budget)] = int(before != after)
            diag.append(delta)
    write(out / "diagnostic.csv", diag)
    print(Counter((r["reason"], r["y"] == 0) for r in diag))


def transfer(base, out, panel):
    rows, _ = snapshot(next(base.glob("GEO-ENGINE-V3/14_*")))
    m = make_pipeline(StandardScaler(), Ridge(alpha=12)).fit(
        [r["x"] for r in rows], [r["y"] for r in rows]
    )
    records = []
    for d in read(panel / "sealed/design.json"):
        k = d["id"]
        data = {
            x["arm"]: x
            for x in read(panel / "qwen25_15b" / (k + ".json"))
            if x["role"] == 0
        }
        v = read(panel / "chosen" / (k + ".json"))["A3"]
        z, b = data["A3"], data["A0"]
        y = (z["correct"] + z["adopted"] - b["correct"] - b["adopted"]) / 2
        pred = (
            float(m.predict([features_only(d["text"], d["questions"], v, "A3")])[0])
            if v != d["text"]
            else 0
        )
        records.append(
            {
                "family": k,
                "edited": int(v != d["text"]),
                "observed": y,
                "predicted": pred,
                "zero_error": abs(y),
                "ridge_error": abs(pred - y),
            }
        )
    write(out / "source-transfer.csv", records)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        train(*map(Path, sys.argv[1:]))
    else:
        transfer(*map(Path, sys.argv[1:]))
