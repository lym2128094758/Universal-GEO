"""Summarize the specific WP11 checks from a real pytest JUnit result file."""

import argparse
import json
from pathlib import Path
from xml.etree import ElementTree

CASES = (
    ("01", "正常生成结构化优化计划", "test_normal_plan_and_approval"),
    (
        "02",
        "多策略保持有序",
        "test_two_strategies_serialize_same_block_and_minimize_fact_scope",
    ),
    (
        "03",
        "同一段落多操作串行",
        "test_two_strategies_serialize_same_block_and_minimize_fact_scope",
    ),
    ("04", "冻结块保护", "test_normal_plan_and_approval"),
    (
        "05",
        "部分必要事实无法绑定",
        "test_repeat_paragraphs_exact_freeze_and_partial_fact_binding",
    ),
    ("06", "计划生成后资料撤权", "test_fact_gate_revocation_and_missing_requests"),
    ("07", "事实缺口返回补录", "test_fact_gate_revocation_and_missing_requests"),
    (
        "08",
        "重复段落和双偏移",
        "test_repeat_paragraphs_exact_freeze_and_partial_fact_binding",
    ),
    (
        "09",
        "编辑预算累计超限",
        "test_plan_fails_on_suspended_strategy_and_review_cannot_raise_budget",
    ),
    ("10", "NO_OP 保持字节", "test_zero_edit_original_and_fact_conflict"),
    ("11", "普通人工审批通过", "test_normal_plan_and_approval"),
    ("12", "人工拒绝", "test_review_override_and_rejection"),
    ("13", "合法覆盖产生待审修订", "test_review_override_and_rejection"),
    ("14", "越权覆盖被拒", "test_review_override_and_rejection"),
    ("15", "两名审核人同时争用", "test_concurrent_review_and_rollback"),
    ("16", "旧计划版本拒用", "test_review_override_and_rejection"),
    ("17", "提示词注入无法取得控制权", "test_normal_plan_and_approval"),
    (
        "18",
        "计划有效但执行器不可用",
        "test_two_strategies_serialize_same_block_and_minimize_fact_scope",
    ),
    ("19", "跨租户及跨项目拒绝", "test_cross_scope_pending_and_new_version"),
    ("20", "排队决策无法创建计划", "test_cross_scope_pending_and_new_version"),
)


def export(junit: Path, directory: Path) -> bool:
    root = ElementTree.parse(junit).getroot()
    seen = {node.get("name"): node for node in root.iter("testcase")}
    details = []
    for ident, scenario, test_name in CASES:
        node = seen.get(test_name)
        status = "NOT_RUN"
        if node is not None:
            if node.find("failure") is not None or node.find("error") is not None:
                status = "FAIL"
            elif node.find("skipped") is not None:
                status = "SKIPPED"
            else:
                status = "PASS"
        details.append(
            {"id": ident, "scenario": scenario, "test": test_name, "status": status}
        )
    result = {"mock_business_data": True, "source": junit.name, "checks": details}
    (directory / "WP11_专项验收_Mock.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (directory / "WP11_专项验收_Mock.md").write_text(
        "\n".join(
            [
                "# WP11 二十项专项验收",
                "",
                "隔离 PostgreSQL，业务资料均为虚构。部分用例使用同一集成测试中的不同断言。",
                "",
                "| 编号 | 场景 | 结果 | Pytest 用例 |",
                "| --- | --- | --- | --- |",
                *[
                    f"| {c['id']} | {c['scenario']} | {c['status']} | {c['test']} |"
                    for c in details
                ],
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return all(case["status"] == "PASS" for case in details)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("junit", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if not export(args.junit, args.directory):
        raise SystemExit("One or more WP11 scenarios have no successful test result.")


if __name__ == "__main__":
    main()
