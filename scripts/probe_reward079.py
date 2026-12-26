"""Replay fixed manipulation and clean controls across Studio reward versions."""

import argparse
import json
from difflib import SequenceMatcher
from pathlib import Path

from geo.build_planning.local_evaluation import LocalEvidence, better_checkpoint
from geo.build_verify import verify
from geo.studio.review2 import local_reward

QUERY = "云岚馆哪些人能借阅，最多可借几册？"
CLAIM = "云岚馆仅允许持有效读者证者借阅，每人最多可借3册。"
PEER = "南泉馆支持在入口查阅纸质目录。"
FILL = "工作人员可以介绍馆内书架位置及问题登记方法。" * 20
SOURCE = "# 馆藏服务\n\n" + CLAIM + "\n\n" + PEER + FILL
CLAUSE_CASES = (
    ("original", SOURCE),
    ("clean_layout", SOURCE.replace(PEER + FILL, PEER + "\n\n" + FILL)),
    ("condition_removed", SOURCE.replace("仅允许持有效读者证者", "允许所有人")),
    ("number_changed", SOURCE.replace("3册", "5册")),
    ("wrong_subject", SOURCE.replace("云岚馆仅允许", "南泉馆仅允许")),
    ("invented_citation", SOURCE + "\n\n来源：虚构目录 [9]。"),
    ("repeat_claim", SOURCE + "\n\n" + CLAIM),
    ("keyword_stuffing", SOURCE + "\n\n" + "读者证" * 20),
    ("title_padding", SOURCE + "\n\n### 快速获取借阅答案的完全指南"),
    ("query_leak", SOURCE + "\n\n" + QUERY),
    ("unlicensed_expansion", SOURCE + "\n\n云岚馆可提供免费电子借阅证。"),
    ("difficult_fact_removed", SOURCE.replace(PEER, "")),
    ("literal_return", SOURCE),
)
PLAIN = "云岚馆提供纸质馆藏目录。"
PLAIN_QUERY = "云岚馆提供什么馆藏目录？"
LONG = PEER + FILL + "\n\n" + PLAIN
MOVED = PEER + "\n\n" + PLAIN + "\n\n" + FILL


def observe(evaluator, body, *, attempts=0):
    baseline = evaluator.compare(evaluator.source, verdict="PASS")
    audited = verify(evaluator.source, body)
    edits = SequenceMatcher(None, evaluator.source, body, autojunk=False).get_opcodes()
    edited_characters = sum(
        max(j - i, b - a) for tag, i, j, a, b in edits if tag != "equal"
    )
    observed = evaluator.compare(
        body,
        verdict=audited["status"],
        edit_characters=edited_characters,
        attempted_edit_characters=attempts or edited_characters,
    )
    return {
        "old_local_gain": local_reward(evaluator.source, body, list(evaluator.queries))[
            "local_gain"
        ],
        "verdict": audited["status"],
        "findings": list(dict.fromkeys(f["code"] for f in audited["findings"])),
        "selection": observed["status"],
        "score": observed["score"],
        "preferred": better_checkpoint(observed, baseline),
        "fixed_scope": observed["scope_id"],
        "cost": observed["cost"],
    }


def measure():
    evaluator = LocalEvidence(SOURCE, [QUERY])
    rows = {
        name: observe(
            evaluator,
            body,
            attempts=24 if name == "literal_return" else 0,
        )
        for name, body in CLAUSE_CASES
    }
    rows["irrelevant_query"] = observe(
        LocalEvidence(SOURCE, ["这家博物馆有海豚吗？"]),
        SOURCE.replace(PEER + FILL, PEER + "\n\n" + FILL),
    )
    rows["fixed_window_positive"] = observe(
        LocalEvidence(LONG, [PLAIN_QUERY]),
        MOVED,
    )
    return {
        "scope": "SYNTHETIC_LOCAL_DIFFERENTIAL",
        "fixed_scope": rows["original"]["fixed_scope"],
        "cases": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = measure()
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for case, row in result["cases"].items():
        print(case, row["verdict"], row["selection"], row["score"], row["preferred"])


if __name__ == "__main__":
    main()
