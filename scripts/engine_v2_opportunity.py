"""M03 estimates retrospective gate feasibility for attempted edits only."""

import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read


def samples(root):
    records = []
    for p in sorted((root / "pool1").glob("U*.json")):
        d = read(p)
        diag = d["diagnosis"]
        for op in ("OP_01A", "OP_02B", "OP_03B"):
            z = [v for v in d["options"].values() if v["operation"] == op]
            if not z:
                continue
            feat = [
                diag["length"],
                len(diag["blocks"]),
                len(diag["signals"]),
                len(diag["sentences"]),
                diag["repeated"],
                *[len(x) for x in diag["query_spans"]],
                int(op == "OP_01A"),
                int(op == "OP_02B"),
            ]
            records.append((p.stem, op, feat, int(any(t["ranked"] for t in z))))
    return records


def train(root, dest):
    rows = samples(root)
    X = np.asarray([r[2] for r in rows])
    y = np.array([r[3] for r in rows])
    g = np.array([r[0] for r in rows])
    probs = np.zeros(len(y))
    for a, b in GroupKFold(n_splits=5).split(X, y, g):
        assert not set(g[a]) & set(g[b])
        scale = StandardScaler().fit(X[a])
        probs[b] = (
            LogisticRegression(C=0.2, max_iter=1000)
            .fit(scale.transform(X[a]), y[a])
            .predict_proba(scale.transform(X[b]))[:, 1]
        )
    report = []
    for f in sorted(set(g)):
        ids = np.where(g == f)[0]
        best = max(ids, key=lambda i: probs[i])
        report.append(
            {
                "family": f,
                "attempted": len(ids),
                "available": sum(y[ids]),
                "top": rows[best][1],
                "pred": probs[best],
                "hit": y[best],
                "abstain": int(probs[best] < 0.5),
            }
        )
    write(dest / "opportunity.csv", report)
    print(
        "groups,attempts,top1,eligible,abstain",
        len(report),
        len(rows),
        sum(z["hit"] for z in report),
        sum(z["available"] > 0 for z in report),
        sum(z["abstain"] for z in report),
    )


if __name__ == "__main__":
    train(*map(Path, sys.argv[1:]))
