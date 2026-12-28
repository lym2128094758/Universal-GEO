"""Dimensional historical outcomes and frozen shadow drift replay."""

import sys
from pathlib import Path
from statistics import mean

import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

from geo.build_lifecycle.drift import monitor
from scripts.engine_train import key
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read, store


def run(base, dest):
    p = base / "GEO-CORE-002"
    docs = read(p / "data/design.json")
    train = read(next(base.glob("GEO-ENGINE-V1/02*/model-v2/snapshot.json")))
    assert len(train) == 139
    data = []
    for z in train:
        d = docs[int(z["family"][1:]) - 1]
        rows = read(p / "trial" / (d["id"] + ".json"))
        main = {
            r["arm"]: r
            for r in rows
            if r["batch"] == "primary" and r["role"] == "hidden0" and "result" in r
        }
        b, v = main["A0"], main[z["arm"]]
        assert (b["request"], v["request"], b["sha"], v["sha"]) == (
            z["reference"],
            z["request"],
            z["source"],
            z["body"],
        )
        diff = {
            k: int(v["result"][k]) - int(b["result"][k])
            for k in ("correct", "adopted", "claim_unverified")
        }
        assert z["target"] == (diff["correct"] + diff["adopted"]) / 2
        other = {
            r["arm"]: r
            for r in rows
            if r["batch"] == "primary" and r["role"] == "hidden1" and "result" in r
        }
        shift = None
        if z["arm"] in other and "A0" in other:
            shift = int(other[z["arm"]]["result"]["correct"]) - int(
                other["A0"]["result"]["correct"]
            )
        data.append(
            {
                "family": z["family"],
                "arm": z["arm"],
                "fold": int(key([3102, z["family"]])[:8], 16) % 5,
                **diff,
                "hit": int(v["hit"]) - int(b["hit"]),
                "other": shift,
                "growth": z["features"][9],
            }
        )
    write(dest / "components.csv", data)
    X = np.array([r["features"] for r in train])
    report = []
    for field in ("correct", "adopted", "hit", "claim_unverified", "other"):
        for fold in range(5):
            a = [
                i
                for i, r in enumerate(data)
                if r["fold"] != fold and r[field] is not None
            ]
            b = [
                i
                for i, r in enumerate(data)
                if r["fold"] == fold and r[field] is not None
            ]
            if not b or not a:
                continue
            scale = StandardScaler().fit(X[a])
            x = scale.transform(X[a])
            v = scale.transform(X[b])
            y = np.array([data[i][field] for i in a])
            if len(set(y != 0)) < 2:
                continue
            prob = (
                LogisticRegression(C=0.2, max_iter=2000)
                .fit(x, y != 0)
                .predict_proba(v)[:, 1]
            )
            pred = Ridge(alpha=12).fit(x[y != 0], y[y != 0]).predict(v) * prob
            report.extend(
                {
                    "family": data[i]["family"],
                    "arm": data[i]["arm"],
                    "field": field,
                    "y": data[i][field],
                    "pred": float(h),
                }
                for i, h in zip(b, pred, strict=True)
            )
    write(dest / "axes.csv", report)
    for field in sorted({z["field"] for z in report}):
        r = [z for z in report if z["field"] == field]
        print(
            field,
            len(r),
            mean(abs(z["y"]) for z in r),
            mean(abs(z["y"] - z["pred"]) for z in r),
        )
    order = sorted(range(len(train)), key=lambda i: train[i]["available_ns"])
    drift = {}
    for arm in ("A3", "A6"):
        losses = [-float(train[i]["target"]) for i in order if train[i]["arm"] == arm]
        cut = len(losses) // 2
        if cut >= 20 and len(set(losses[:cut])) > 1:
            drift[arm] = monitor(losses[:cut], losses[cut:])
    store(dest / "drift.json", drift)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
