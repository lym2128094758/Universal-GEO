"""Weak supervision diagnostics on historical development families only."""

import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import multilabel_confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import GroupKFold
from sklearn.svm import LinearSVC

from geo.studio.pool_v2 import diagnose
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read

INTENT = {
    "定义": "是什|何謂|稱為|哪一種",
    "价格": "价格|費用|多少錢",
    "比较": "相比|哪一個|何者|較",
    "推荐": "推荐|建議",
    "条件": "如果|哪種情況|條件",
    "流程": "怎麼|如何|怎樣",
    "参数": "多少|幾|多大|多長",
    "优劣": "優點|缺點|優勢",
    "核验": "真實|證據|證明",
    "时间": "何時|哪年|哪一年|幾年|何年|時期",
    "对象": "誰|哪些人|哪位",
    "风险": "風險|危险|危險",
    "综合": "以及|分別|同時",
}


def train(docs, dest):
    flags = []
    texts = []
    families = []
    queries = []
    qgroups = []
    for d in docs:
        t = d["text"]
        qs = d["questions"]
        diag = diagnose(t, qs)
        queries.extend(qs)
        qgroups.extend([d["id"]] * len(qs))
        texts.append(t)
        families.append(d["id"])
        tags = Counter(x[0] for x in diag["signals"])
        flags.append(
            [
                not re.search("摘要|要點|概述", t[:120]),
                not any(u[0] < 256 for a in diag["query_spans"] for u in a),
                len(diag["blocks"]) == 1 and len(t) > 900,
                tags["指代"] > 0,
                tags["数字"] > 0 and not tags["条件"],
                not tags["来源"],
                not tags["时间"],
                not all(diag["query_spans"]),
                bool(diag["repeated"]),
            ]
        )
    intents = [[bool(re.search(rx, q)) for rx in INTENT.values()] for q in queries]
    report = []
    for task, corpus, groups, names, Y in [
        (
            "M01",
            queries,
            qgroups,
            list(INTENT) + ["其他"],
            [r + [not any(r)] for r in intents],
        ),
        (
            "M02",
            texts,
            families,
            [
                "无摘要词",
                "证据不前置",
                "单段长文",
                "段首指代",
                "数字无条件词",
                "无来源词",
                "无时间词",
                "无匹配槽",
                "重复段",
            ],
            flags,
        ),
    ]:
        y = np.array(Y, dtype=int)
        for model in ["lr", "svm" if task == "M01" else "forest"]:
            pred = np.zeros_like(y)
            prob = np.zeros_like(y, dtype=float)
            for a, b in GroupKFold(n_splits=5).split(corpus, groups=groups):
                assert not set(np.array(groups)[a]) & set(np.array(groups)[b])
                vec = TfidfVectorizer(
                    analyzer="char", ngram_range=(1, 2), max_features=5000
                )
                X = vec.fit_transform([corpus[i] for i in a])
                V = vec.transform([corpus[i] for i in b])
                for j in range(len(names)):
                    if len(set(y[a, j])) == 1:
                        prob[b, j] = y[a[0], j]
                        continue
                    est = {
                        "lr": LogisticRegression(class_weight="balanced", max_iter=700),
                        "svm": LinearSVC(class_weight="balanced"),
                        "forest": RandomForestClassifier(
                            n_estimators=40, class_weight="balanced", random_state=42
                        ),
                    }[model].fit(X, y[a, j])
                    prob[b, j] = (
                        est.predict_proba(V)[:, 1]
                        if model != "svm"
                        else 1 / (1 + np.exp(-est.decision_function(V)))
                    )
            pred = (prob >= 0.5).astype(int)
            precision, recall, f1, support = precision_recall_fscore_support(
                y, pred, zero_division=0, average=None
            )
            for j, m in enumerate(multilabel_confusion_matrix(y, pred)):
                tn, fp, fn, tp = m.ravel()
                report.append(
                    {
                        "task": task,
                        "model": model,
                        "label": names[j],
                        "groups": len(set(groups)),
                        "n": len(groups),
                        "positive": support[j],
                        "precision": precision[j],
                        "recall": recall[j],
                        "f1": f1[j],
                        "brier_or_score_mse": np.mean((prob[:, j] - y[:, j]) ** 2),
                        "tn": tn,
                        "fp": fp,
                        "fn": fn,
                        "tp": tp,
                    }
                )
            print(task, model, len(groups), np.mean(f1[support > 0]))
    write(dest / "weak.csv", report)


def inventory(root, dest):
    out = []
    for p in sorted(root.iterdir()):
        if not p.is_dir() or not re.match(
            "GEO-(?:AUTONOMOUS-RD|EXP|EXEC|PLAN|VERIFY|MODEL|MVP|CORE|ENGINE)", p.name
        ):
            continue
        counts = Counter()
        for f in p.rglob("*"):
            if not f.is_file() or any(
                x in f.parts
                for x in [".git", ".venv", "node_modules", "ml", "__pycache__"]
            ):
                continue
            if f.suffix in (".csv", ".jsonl", ".json", ".sqlite", ".db", ".parquet"):
                counts[f.suffix] += 1
        out.append(
            {
                "source": p.name,
                **{
                    ext: counts[ext]
                    for ext in (".csv", ".jsonl", ".json", ".sqlite", ".db", ".parquet")
                },
                "status": "snapshot checked separately"
                if p.name in {"GEO-CORE-002", "GEO-ENGINE-V1"}
                else "inventory only, no pooled labels",
            }
        )
    write(dest / "inventory.csv", out)


if __name__ == "__main__":
    base, dest = map(Path, sys.argv[1:])
    train(read(base / "GEO-CORE-002/data/design.json"), dest)
    inventory(base, dest)
