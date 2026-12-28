"""Observed method-level development opportunity, separate from a hand-labeled decision."""

import sys
from collections import Counter, defaultdict
from pathlib import Path

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

from scripts.engine_v2_width import write
from scripts.engine_v3_models import pairs, snapshot


def run(folder, out):
    data, _ = snapshot(folder)
    groups = defaultdict(list)
    for r in data:
        if r["method"] != "ORIGINAL":
            groups[r["family"], r["method"]].append(r)
    items = []
    for (k, m), rows in groups.items():
        # One prespecified first alternative per method prevents best-of-many labels.
        z = min(rows, key=lambda r: (r["arm"] != "A3", r["arm"]))
        items.append(
            {
                "family": k,
                "method": m,
                "arm": z["arm"],
                "y": z["y"],
                "features": z["x"][2:9] + z["x"][11:12] + z["x"][14:18],
            }
        )
    X = np.array([r["features"] for r in items])
    g = np.array([r["family"] for r in items])
    y = np.array([r["y"] for r in items])
    table = []
    for tr, te in [*GroupKFold(5).split(X, groups=g), (np.arange(len(g)), None)]:
        sc = StandardScaler().fit(X[tr])
        x = sc.transform(X[tr])
        lr = LogisticRegression(C=0.2, max_iter=1000, class_weight="balanced").fit(
            x, y[tr] > 0
        )
        diff, lab, w, _ = pairs([items[i] for i in tr], x, y[tr])
        bt = LogisticRegression(C=0.1, max_iter=1000, fit_intercept=False).fit(
            diff, lab, sample_weight=w
        )
        if te is None:
            joblib.dump((sc, lr, bt), out / "M03.joblib", compress=3)
            break
        assert not set(g[tr]) & set(g[te])
        freq = Counter(items[i]["method"] for i in tr if y[i] > 0)
        for k in sorted(set(g[te])):
            ix = np.where(g == k)[0]
            z = sc.transform(X[ix])
            qs = next((i for i in ix if items[i]["method"] == "QA"), None)
            rule = next(
                (
                    i
                    for i in ix
                    if items[i]["method"] == "LEAD" and items[i]["features"][0] > 1
                ),
                qs,
            )
            choices = {
                "fixed_qa": qs,
                "frequency": max(ix, key=lambda i: freq[items[i]["method"]]),
                "rule": rule,
                "classifier": ix[lr.predict_proba(z)[:, 1].argmax()],
                "ranker": ix[bt.decision_function(z).argmax()],
                "oracle": max(ix, key=lambda i: y[i]),
            }
            for name, i in choices.items():
                score = y[i] if i is not None else 0
                table.append(
                    {
                        "family": k,
                        "methods": len(ix),
                        "policy": name,
                        "chosen": items[i]["method"] if i is not None else "KEEP",
                        "gain": score,
                        "positive": int(score > 0),
                        "harm": int(score < 0),
                    }
                )
    write(out / "M03.csv", table)
    print(
        "M03",
        len(set(g)),
        Counter(r["methods"] for r in table if r["policy"] == "oracle"),
        Counter(r["policy"] for r in table if r["positive"]),
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
