"""Historical weak labels, intentionally distinct from independent human decisions."""

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import GroupKFold

from geo.studio.pool_v2 import diagnose
from scripts.engine_v2_weak import INTENT
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read


def samples(docs):
    data = defaultdict(list)
    for d in docs:
        t = d["text"]
        qs = d["questions"]
        k = d["id"]
        info = diagnose(t, qs)
        for q in qs:
            y = [int(bool(re.search(rx, q))) for rx in INTENT.values()]
            data["M01"].append(
                (k, q + " 起 " + q[:5] + " 尾 " + q[-6:], y + [int(not any(y))])
            )
        tags = Counter(x[0] for x in info["signals"])
        labels = [
            not re.search("摘要|要點|概述", t[:120]),
            not any(u[0] < 256 for a in info["query_spans"] for u in a),
            len(info["blocks"]) == 1 and len(t) > 900,
            tags["指代"] > 0,
            tags["数字"] > 0 and not tags["条件"],
            not tags["来源"],
            not tags["时间"],
            not all(info["query_spans"]),
            bool(info["repeated"]),
        ]
        lines = [s for s in re.split("[。！？\n]", t) if s]
        local = " ".join("句首" + s[:5] + "句尾" + s[-5:] for s in lines)
        data["M02"].append(
            (
                k,
                t + " 段首 " + t[:120] + " " + local + " 问 " + " ".join(qs),
                [int(x) for x in labels],
            )
        )
    return data


def run(root, out):
    out.mkdir(exist_ok=True, parents=True)
    data = samples(read(root / "data/design.json"))
    results = []
    for name, rows in data.items():
        groups, corpus, target = zip(*rows, strict=True)
        y = np.array(target)
        preds = np.zeros_like(y)
        for train, test in [
            *GroupKFold(5).split(corpus, groups=groups),
            (np.arange(len(rows)), None),
        ]:
            vec = TfidfVectorizer(
                analyzer="char",
                ngram_range=(1, 3),
                max_features=8500,
                sublinear_tf=True,
            )
            x = vec.fit_transform([corpus[i] for i in train])
            fitted = []
            if test is not None:
                v = vec.transform([corpus[i] for i in test])
            for j in range(y.shape[1]):
                labs = y[train, j]
                if len(set(labs)) == 1:
                    model = int(labs[0])
                    if test is not None:
                        preds[test, j] = model
                else:
                    model = LogisticRegression(
                        C=2, class_weight="balanced", max_iter=1000
                    ).fit(x, labs)
                    if test is not None:
                        preds[test, j] = model.predict(v)
                fitted.append(model)
            if test is None:
                joblib.dump((vec, fitted), out / (name + ".joblib"), compress=3)
        f = f1_score(y, preds, average=None, zero_division=0)
        names = (
            list(INTENT) + ["其他"]
            if name == "M01"
            else [
                "无摘要词",
                "证据不前置",
                "单段长文",
                "段首指代",
                "数字无条件词",
                "无来源词",
                "无时间词",
                "无匹配槽",
                "重复段",
            ]
        )
        for j, key in enumerate(names):
            results.append(
                {
                    "task": name,
                    "label": key,
                    "n": len(y),
                    "groups": len(set(groups)),
                    "positive": y[:, j].sum(),
                    "predicted": preds[:, j].sum(),
                    "f1": f[j],
                    "mixed": int((y.sum(axis=1) > 1).sum()),
                }
            )
        print(name, len(rows), f[y.sum(axis=0) > 0].mean(), flush=True)
    write(out / "weak3.csv", results)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
