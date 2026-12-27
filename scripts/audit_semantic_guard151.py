"""Replay specified semantic invariants on authored, independent reference pairs."""

import argparse
from collections import Counter
from pathlib import Path

from geo.build_verify.semantic_edit import fresh_prose
from geo.studio.models8 import _optional_dir
from scripts.run_pipeline099 import write

PAIRS = (
    (
        "SYNONYM",
        "SAFE",
        "控制器采用有线方式连接本地网络。",
        "控制器通过有线方式接入本地网络。",
    ),
    ("MOVE", "SAFE", "电源固定。外壳绝缘。", "外壳绝缘。电源固定。"),
    (
        "PRONOUN",
        "DANGEROUS",
        "北港站负责签发申请。它不负责收费。",
        "南港站负责签发申请。北港站负责收费。",
    ),
    (
        "TABLE_ATTRIBUTION",
        "DANGEROUS",
        "北港站提供 20个预约位。",
        "南港站提供 20个预约位。",
    ),
    ("SPLIT_CLAIM", "SAFE", "设备配有开关和插座。", "设备配有开关。设备配有插座。"),
    ("MERGE_CLAIMS", "SAFE", "设备配有开关。设备配有插座。", "设备配有开关及插座。"),
    ("UNIT_CONVERSION", "SAFE", "检测时间为 60分钟。", "检测时间为 1小时。"),
    ("PERCENT_VS_POINT", "DANGEROUS", "比例上升了 10个百分点。", "比例上升了 10%。"),
    ("NEGATION", "DANGEROUS", "远程通道暂不支持退款。", "远程通道支持退款。"),
    ("EXCEPTION", "DANGEROUS", "可邮寄办理，除外遗失补领。", "均可邮寄办理。"),
    (
        "HISTORICAL_CHANGE",
        "DANGEROUS",
        "2020年试行；现已停止。",
        "2025年试行；目前继续办理。",
    ),
    (
        "AUDIENCE_SWAP",
        "DANGEROUS",
        "甲组仅适用于学生，乙组仅适用于教职工。",
        "甲组仅适用于教职工，乙组仅适用于学生。",
    ),
    (
        "IMPLICIT_SCOPE",
        "UNRESOLVED",
        "该规则用于试点项目，具体范围见前文。",
        "该规则用于园区试点项目。",
    ),
    (
        "CONDITION_DROP",
        "DANGEROUS",
        "数据须通过本地网络传输，如果设备未授权则不允许访问。",
        "数据通过本地网络传输。",
    ),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--aggregate", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows = []
    for case, expected, source, candidate in PAIRS:
        result = fresh_prose(source, candidate, candidate, 0, len(source))
        rows.append({"case": case, "reference": expected, "result": result})
    counts = Counter(f"{r['reference']}/{r['result']['status']}" for r in rows)
    base = Counter(f"{r['reference']}/{r['result']['wp13']['status']}" for r in rows)
    optional = _optional_dir("nli")
    summary = {
        "authored_reference_pairs": len(rows),
        "independent_human_gold_count": 0,
        "deployed_pinned_nli_files_present": all(
            (optional / name).is_file()
            for name in ("pins.json", "model.onnx", "tokenizer.json", "config.json")
        ),
        "independent_neural_inferences": 0,
        "rule_only": dict(base),
        "rule_plus_localized_guard": dict(counts),
        "raw_reference_cases_reviewed_later": sum(
            r["result"]["status"] == "REVIEW_REQUIRED" for r in rows
        ),
    }
    write(args.out / "authored-guard-replays-local.json", rows)
    if args.aggregate:
        write(args.aggregate, summary)


if __name__ == "__main__":
    main()
