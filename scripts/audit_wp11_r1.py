"""Read-only comparison of R1 research assets against the installed WP09 baseline."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from geo.decision.plan_builder import RECIPES
from geo.features.manifest import manifest
from geo.strategies.dsl_validator import validate_definition
from geo.strategies.loader import BASELINE_IDS
from geo.strategies.operations import Operation

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs"
DETERMINISTIC = {
    "OP_01B",
    "OP_04B",
    "OP_04D",
    "OP_05C",
    "OP_06A",
    "OP_06C",
    "OP_07A",
    "OP_07B",
    "OP_07C",
    "OP_08A",
    "OP_08B",
    "OP_09A",
    "OP_09B",
    "OP_09C",
    "OP_09D",
    "OP_10A",
    "OP_10B",
    "OP_10C",
    "OP_11A",
    "OP_15A",
    "OP_15B",
    "OP_15C",
    "OP_15E",
}
EXCEPTIONS = {
    "OP_02A": ("WP08", "文章诊断"),
    "OP_03A": ("WP10", "结构化计划的候选查询筛选"),
    "OP_08C": ("WP13", "事实核验"),
    "OP_09E": ("WP13", "质量校验"),
    "OP_12A": ("WP08", "特征提取"),
    "OP_12B": ("WP06/WP10", "知识检索与闭卷事实绑定"),
    "OP_13A": ("WP06/WP10", "授权知识检索"),
    "OP_13B": ("WP12", "事实补充"),
    "OP_13C": ("WP12", "事实补充"),
    "OP_13D": ("WP13", "事实核验"),
    "OP_14B": ("WP12", "事实补充"),
    "OP_16A": ("WP08/WP11", "技术整改工单"),
    "OP_16B": ("WP08/WP11", "技术整改工单"),
    "OP_16C": ("WP08/WP11", "技术整改工单"),
    "OP_16D": ("WP08/WP11", "技术整改工单"),
    "OP_17A": ("WP12", "事实补充与人工确认"),
    "OP_17B": ("WP13/WP12", "级联核验后再安排文本修改"),
    "OP_17C": ("WP10/WP11", "决策门禁与人工确认"),
    "OP_18A": ("WP12", "字节恒等操作"),
    "OP_18B": ("WP10/WP14", "决策门禁与观测"),
    "OP_18C": ("WP10", "决策门禁"),
}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_csv(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as rows:
        return list(csv.DictReader(rows))


def run(research: Path) -> tuple[dict, list[tuple]]:
    assets = research / "machine_readable"
    live_edges = read_json(CONFIG / "strategies/relations_v1.json")
    edges = read_json(assets / "baseline_compatible_relationships.json")["relations"]
    proposals = read_json(assets / "candidate_relationships.json")
    diffs = read_csv(assets / "relationship_diff.csv")
    coverage = read_csv(assets / "strategy_trigger_coverage.csv")
    supply = read_csv(assets / "feature_supply_matrix.csv")
    parameters = read_json(assets / "strategy_parameters_v2.json")["parameters"]
    links = read_csv(assets / "operation_parameter_mapping.csv")
    rules = read_json(assets / "strategy_trigger_rules_v2.json")
    operations = read_json(assets / "atomic_operations_v2.json")
    live_ops = read_json(CONFIG / "operations/operations_v1.json")
    paired = {row["operation_id"]: row for row in operations["operations"]}

    def edge_keys(rows):
        return {json.dumps(row, sort_keys=True) for row in rows}

    assert len(live_edges) == len(edges) == 32 and edge_keys(live_edges) == edge_keys(
        edges
    )
    assert all(edge["weight"] == 0 for edge in edges)
    conditional = next(
        e
        for e in edges
        if e["source"] == "STR_CORE_0004" and e["target"] == "STR_CORE_0014"
    )
    assert conditional["kind"] == "REQUIRES" and conditional["condition"]
    assert len(proposals["candidate_additions"]) == 17
    assert len(proposals["baseline_semantic_changes_requiring_owner"]) == 6
    assert len(diffs) == 49 and len(coverage) == 14 and len(supply) == 72
    assert (
        set(paired) == {row["operation_id"] for row in live_ops} and len(paired) == 62
    )
    assert all(set(op) == set(operations["canonical_fields"]) for op in paired.values())
    assert len(parameters) == len(links) == 87
    by_param = {
        p["parameter_id"]: (p["strategy_id"], p["operation_id"]) for p in parameters
    }
    assert by_param == {
        r["parameter_id"]: (r["strategy_id"], r["operation_id"]) for r in links
    }
    assert all(
        op_id in paired
        and paired[op_id]["parent_strategy_id"] == parent
        and parameter_id in paired[op_id]["parameter_ids"]
        for parameter_id, (parent, op_id) in by_param.items()
    )
    ids = {row["strategy_id"] for row in rules["wp09_compatible_rules"]}
    assert ids == set(BASELINE_IDS)
    assert {row["strategy_id"] for row in rules["research_extended_rules"]} == ids
    identical_rules = 0
    registry = {op["operation_id"]: Operation.model_validate(op) for op in live_ops}

    for row in rules["wp09_compatible_rules"]:
        card = read_json(CONFIG / f"strategies/{row['strategy_id']}.json")
        definition = card["definition"]
        checked = definition | {"conditions": row["wp09_conditions"]}
        operation_ids = [
            key
            for key, op in registry.items()
            if op.parent_strategy_id == row["strategy_id"]
        ]
        validate_definition(checked, operation_ids=operation_ids, operations=registry)
        identical_rules += row["wp09_conditions"] == definition["conditions"]
    runtime_features = manifest()["features"]
    assert len(runtime_features) == 20
    recipes = {rule[0] for rule in RECIPES.values()}
    matrix = []
    for op in live_ops:
        key = op["operation_id"]
        r1 = paired[key]
        assert r1["parent_strategy_id"] == op["parent_strategy_id"]
        assert r1["wp09_operation_type"] == op["operation_type"]
        assert r1["wp09_implementation_status"] == op["implementation_status"]
        owner, role = EXCEPTIONS.get(
            key,
            ("WP12", "确定性文本修改" if key in DETERMINISTIC else "大模型受控改写"),
        )
        binding = (
            "已登记编辑槽"
            if key in recipes
            else "工单"
            if key.startswith("OP_16")
            else "保持原文"
            if key == "OP_18A"
            else "仅登记归属"
        )
        matrix.append(
            (
                key,
                op["operation_version"],
                op["name"],
                owner,
                role,
                r1["recommended_module_owner"],
                binding,
                op["implementation_status"],
            )
        )
    result = {
        "exact_relationships": len(edges),
        "conditional_baseline": conditional,
        "research_only_added_relationships": 17,
        "research_only_semantic_changes": 6,
        "relationship_diff_rows": len(diffs),
        "feature_supply_rows": len(supply),
        "registered_feature_count": len(runtime_features),
        "trigger_coverage_rows": len(coverage),
        "wp09_compatible_rules_validated": len(ids),
        "identical_condition_trees": identical_rules,
        "operation_count": len(live_ops),
        "definition_only": 61,
        "companion_operation_owners": Counter(row[3] for row in matrix),
        "parameter_count": len(by_param),
        "applied_research_parameters": 0,
    }
    return result, matrix


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research", type=Path)
    parser.add_argument("--mapping", type=Path)
    arguments = parser.parse_args()
    result, matrix = run(arguments.research)
    print(json.dumps(result, ensure_ascii=True, indent=2))
    if arguments.mapping:
        lines = [
            "# WP11 62 项原子操作工程归属",
            "",
            (
                "逐项核对 WP09 登记版本、父策略、原状态与 R1 的 36 字段记录。归属是工程拆分。"
                " WP11 只登记有明确槽位规则的操作。技术工单只保存已登记操作引用，执行资格仍关闭。"
                " 文本执行、事实核验与修改后验证由后续相应工作包实施。"
            ),
            "",
            "| 原 ID | 版本 | 冻结名称 | 工程归属 | 行为 | R1 建议 | WP11 绑定 | WP09 状态 |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
            *["| " + " | ".join(row) + " |" for row in matrix],
        ]
        arguments.mapping.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
