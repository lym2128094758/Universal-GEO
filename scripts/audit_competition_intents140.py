"""Verify a small authored intent challenge separately from the natural question split."""

import argparse
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from scripts.run_local_patch118 import read_jsonl
from scripts.run_pipeline099 import write

SUP = "Web/HTML/Reference/Elements/sup"
TOP = "Web/CSS/Reference/Properties/border-top-style"
BOTTOM = "Web/CSS/Reference/Properties/border-bottom-style"
SPEC = (
    ("FACT", "border-top-style 改变元素的哪一边？", ((TOP, ("上边框",)),)),
    (
        "MULTI_PROPERTY",
        "row-gap 和 column-gap 分别控制哪一维的间距？",
        (
            ("Web/CSS/Reference/Properties/row-gap", ("行元素之间",)),
            ("Web/CSS/Reference/Properties/column-gap", ("列之间",)),
        ),
    ),
    (
        "RECOMMENDATION",
        "写复杂的指数公式时，上标元素文档推荐用什么？",
        ((SUP, ("MathML",)),),
    ),
    (
        "AUDIENCE",
        "南峇山的山径适合哪类旅客？",
        (("cmrc:train:TRAIN_1146", ("初次攀爬",)),),
    ),
    (
        "CONDITION",
        "只为抬高商标文字的外观时，有哪种 CSS 实现？",
        ((SUP, ("vertical-align",)),),
    ),
    (
        "PRICE",
        "根据 DVD-Video 资料，获得所述规范授权的费用是多少？",
        (("cmrc:train:TRAIN_2102", ("5,000美元",)),),
    ),
    (
        "MULTI_SPAN",
        "上标元素文档分别如何说明外观用途和省略标签？",
        ((SUP, ("不能仅用于呈现或外观", "开始标签和结束标签都不能省略")),),
    ),
    (
        "MULTI_SOURCE",
        "需要分别设置上、下边框的样式，哪两个 CSS 属性对应这两条边？",
        ((TOP, ("上边框",)), (BOTTOM, ("底部",))),
    ),
    (
        "REVERSE_CONDITION",
        "哪些情况下不该把 HTML 上标仅作为视觉抬高的工具？",
        ((SUP, ("不能仅用于呈现或外观",)),),
    ),
    (
        "NO_ANSWER_IN_FIXED_SOURCE",
        "按这组 CSS 属性文档，使用上边框样式需按年支付多少费用？",
        ((TOP, ()), (BOTTOM, ())),
    ),
)


def build(rows):
    by_id = {d["id"]: d for d in rows}
    records = []
    for intent, query, targets in SPEC:
        refs = []
        for key, anchors in targets:
            doc = by_id[key]
            refs.append(
                {
                    "document_id": key,
                    "source_sha256": fingerprint(doc["text"]),
                    "answer_spans": [
                        (doc["text"].index(a), doc["text"].index(a) + len(a))
                        for a in anchors
                    ],
                }
            )
        records.append(
            {
                "intent": intent,
                "query": query,
                "references": refs,
                "origin": "AUTHORED_CHALLENGE_FROM_PINNED_NATURAL_SOURCES",
                "scope": "SEPARATE_CURATED_INTENT_FIXTURE_NOT_RANDOM_OR_HELD_OUT",
                "answerable_in_passed_set": intent != "NO_ANSWER_IN_FIXED_SOURCE",
            }
        )
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--aggregate", type=Path)
    args = parser.parse_args()
    notes = build(
        read_jsonl(args.freeze / "full-article-catalog.jsonl")
        + read_jsonl(args.freeze / "excerpt-competitors.jsonl")
    )
    write(args.out, notes)
    if args.aggregate:
        write(
            args.aggregate,
            {
                "challenge_rows": len(notes),
                "intents": sorted(Counter(r["intent"] for r in notes)),
                "natural_questions_modified": 0,
                "added_to_holdout_denominator": 0,
            },
        )


if __name__ == "__main__":
    main()
