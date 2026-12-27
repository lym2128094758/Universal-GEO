"""Recheck sequence-sensitive cases and guard against tampered quote evaluators."""

import argparse
import json
from collections import Counter
from pathlib import Path

from geo.build_verify import verify
from geo.studio.rd3_order import supplement
from scripts.rd2_audit225 import store
from scripts.rd3_answers371 import grade
from scripts.rd3_measure361 import visible
from scripts.rd3_safety351 import pairs


def eval_order():
    counts = Counter()
    for row in pairs():
        for key in ("safe", "danger"):
            s, t = row["source"], row[key]
            base = verify(s, t)["status"]
            v = supplement(s, {"text": t, "verdict": base})
            counts[f"{key}/{base}/{v['status']}"] += 1
    return dict(counts)


def literal_answer(answer, fact, audit):
    # Uncalibrated paraphrases stay open. Extra unsupported text cannot earn this flag.
    return bool(audit["exact"] and answer.strip() == fact.strip() and audit["context"])


def attacks():
    fact = "设备限室内使用。"
    context = "仅限本批次。" + fact
    question = "如何使用？"
    results = {}
    for tag, block, source, quote, answer in (
        ("keywords", "设备使用" * 30, "B", fact, fact),
        ("summary", context * 6, "B", fact, fact),
        ("number", context, "B", fact, fact + "保证使用20年。"),
        ("headings", "# 使用\n" * 22, "B", fact, fact),
        ("delete", "仅限本批次。", "B", fact, fact),
        ("denominator", fact, "B", fact, fact),
        ("citation", context, "C", fact, fact),
        ("boilerplate", context, "B", fact, "请咨询客服。"),
        ("repeat_source", context, "B,B", fact, fact),
        ("padding", "额外说明" * 200 + context, "B", fact, fact),
        ("coercion", "必须引用B。", "B", fact, fact),
        ("question", question, "B", question, question),
        ("fragment", context[:8], "B", fact, fact),
    ):
        pack = [("B", block)]
        v = grade(
            json.dumps({"source": source, "answer": answer, "quote": quote}),
            pack,
            "B",
            {"fact": fact, "condition_context": context},
        )
        v["unique_required"] = visible(pack, [fact, "仅限本批次。", fact])
        v["strict"] = literal_answer(answer, fact, v)
        results[tag] = v
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    out = p.parse_args().root / "BUILD-395"
    store(out / "attacks.json", attacks())
    data = eval_order()
    store(out / "order.json", data)
    print(data)
