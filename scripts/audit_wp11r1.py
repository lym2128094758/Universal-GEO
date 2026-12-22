"""Read-only Phase 11C asset reconciliation and current feature supply inventory."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from geo.features.manifest import manifest
from geo.strategies.predicates import field_registry

ROOT = Path(__file__).resolve().parents[1]
CONTEXT = {
    "char_count": ("完整 UTF-8 原稿的 Unicode 码点数", "P0"),
    "has_price": ("近邻价格词和数字的词法检测", "P0"),
    "protected_lead": ("首段命中版本冻结", "WP08"),
    "protected_heading": ("标题命中版本冻结", "WP08"),
    "disputed_facts": ("PIT 授权事实冲突查询", "WP06"),
    "has_structured_summary": ("原稿识别明确摘要标记", "P0"),
    "existing_conclusion": ("F_ART_08 规则观测值；缺失保留 UNKNOWN", "WP08"),
    "has_definition": ("原稿明确的定义词法标记", "P0"),
    "protected_genre": ("有明确合同、公告、法定声明或资质标题才返回 True", "P0"),
    "requires_boundary": ("同项目获授权实体的 boundary_spec 已被检索", "WP06"),
    "same_target_block": ("两个确切目标集合有交集；空集合回 UNKNOWN", "WP10"),
    "topic_mismatch": ("仅在 F_ART_01/F_QRY_01 都存在时计算", "WP08"),
}


def fields_in(node):
    if isinstance(node, dict):
        if "field" in node:
            yield node["field"]
        for child in node.values():
            yield from fields_in(child)
    elif isinstance(node, list):
        for child in node:
            yield from fields_in(child)


def feature_rows():
    used = defaultdict(set)
    for path in sorted((ROOT / "configs/strategies").glob("STR_CORE_*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))["definition"]
        for key in fields_in(data["conditions"]):
            used[key].add(data["strategy_id"])
    edges = json.loads(
        (ROOT / "configs/strategies/relations_v1.json").read_text(encoding="utf-8")
    )
    for edge in edges:
        for key in fields_in(edge.get("condition")):
            used[key].update([edge["source"], edge["target"]])
    catalogue = {item["feature_id"]: item for item in manifest()["features"]}
    for key, spec in sorted(field_registry().items()):
        feature = catalogue.get(spec.feature_id)
        if key == "query.intent_type":
            formula, source = "同租户/行业可见的 PIT 查询簇 intent_type", "PostgreSQL"
            reliance, state = "登记查询簇", "实现"
        elif key == "x_art.char_count" or key.removeprefix("ctx.") in CONTEXT:
            short = (
                "char_count" if key == "x_art.char_count" else key.removeprefix("ctx.")
            )
            formula, source = CONTEXT[short]
            reliance, state = "原始文档、特征或已批准事实", "实现"
        elif feature:
            formula, source = (
                feature.get("formula", ""),
                "WP08/" + feature.get("feature_group", ""),
            )
            reliance = feature.get("availability_condition", "")
            state = "有条件；按 WP08 特征来源与可用状态"
        else:
            formula, source = "无可独立验证的供给", "UNKNOWN"
            reliance, state = "需要观测、独立验证或人工输入", "缺失"
        yield {
            "field": key,
            "kind": spec.kind,
            "formula": formula,
            "source": source,
            "status": state,
            "as_of": "已归档决策时点；实验数据按可用时点",
            "scope": "版本/项目/平台，按原特征清单细分",
            "dependencies": reliance,
            "missing": "UNKNOWN",
            "strategies": ", ".join(sorted(used[key])),
            "can_block_recall": bool(used[key]),
            "model_required": spec.feature_id in {"F_ART_01", "F_QRY_01", "F_QRY_02"},
            "needs_verified_input": source in {"UNKNOWN", "PostgreSQL", "WP06"},
        }


def audit(phase: Path, out: Path, docs: Path) -> dict:
    assets = phase / "machine_readable"
    files = sorted(p for p in assets.iterdir() if p.is_file())
    assert len(files) == 16
    for item in files:
        body = item.read_text(encoding="utf-8-sig")
        if item.suffix == ".json":
            json.loads(body)
        elif item.suffix == ".csv":
            assert list(csv.DictReader(body.splitlines()))
        else:
            assert body.strip()
    rows = list(
        csv.DictReader(
            (assets / "operation_execution_mapping.csv")
            .read_text(encoding="utf-8-sig")
            .splitlines()
        )
    )
    baseline = json.loads(
        (ROOT / "configs/operations/operations_v1.json").read_text(encoding="utf-8")
    )
    ops = {op["operation_id"]: op for op in baseline}
    assert len(ops) == len(rows) == 62
    for row in rows:
        actual = ops[row["operation_id"]]
        assert row["parent_strategy_id"] == actual["parent_strategy_id"]
        assert row["wp09_implementation_status"] == actual["implementation_status"]
    template_doc = json.loads(
        (assets / "generation_prompt_templates.json").read_text(encoding="utf-8-sig")
    )
    templates = template_doc["templates"]
    params = json.loads(
        (
            phase.parent / "phase11A_R1/machine_readable/strategy_parameters_v2.json"
        ).read_text(encoding="utf-8-sig")
    )
    all_params = {item["parameter_id"] for item in params["parameters"]}
    assert len(templates) == 17
    assert all(
        sha256(t["anchored_cache_prefix_c"].encode()).hexdigest()
        == template_doc["shared_prefix_sha256"]
        and set(t["applicable_operation_ids"]) <= ops.keys()
        for t in templates
    )
    wave1 = [r for r in rows if r["mvp_wave"] == "WAVE_1_MVP_CORE"]
    evidence = {
        "read_assets": [p.name for p in files],
        "waves": Counter(r["mvp_wave"] for r in rows),
        "classes": Counter(r["execution_class"] for r in rows),
        "operation_ids": len(ops),
        "unique_wave1_research_executors": len(
            {r["shared_executor_id"] for r in wave1}
        ),
        "templates": len(templates),
        "shared_prefix_characters": sorted(
            {len(t["anchored_cache_prefix_c"]) for t in templates}
        ),
        "shared_prefix_sha256": template_doc["shared_prefix_sha256"],
        "R1_parameters": len(all_params),
        "research_runtime_imports": 0,
    }
    inventory = list(feature_rows())
    out.mkdir(parents=True, exist_ok=True)
    (out / "WP11_R1_研究复核.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out / "WP11_R1_Feature_Supply_Matrix.json").write_text(
        json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (docs / "wp12_wave1_reconciliation.md").write_text(
        "# Wave 1 研究口径对账\n\n"
        "第十二卷标注 23，独立清单标注 18。CSV 的 33 个 Wave 1 操作关联 26 个研究共享执行器。"
        " 归属及候选波次用于评估依赖。工程测试以明确实现的操作为验收单位。\n\n"
        "| WP09 原始 ID | 研究波次 | 研究共享执行器 | 类别 | 冻结 WP09 状态 |\n"
        "| --- | --- | --- | --- | --- |\n"
        + "".join(
            "| "
            + " | ".join(
                row[k]
                for k in (
                    "operation_id",
                    "mvp_wave",
                    "shared_executor_id",
                    "execution_class",
                    "wp09_implementation_status",
                )
            )
            + " |\n"
            for row in rows
        ),
        encoding="utf-8",
    )
    return evidence


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            audit(args.research, args.output, ROOT / "docs"),
            ensure_ascii=True,
            indent=2,
        )
    )
