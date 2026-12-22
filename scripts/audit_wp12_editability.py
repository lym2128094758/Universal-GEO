"""Audit completed pipeline records without rerunning or editing their inputs."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from geo.decision.plan_builder import RECIPES
from geo.generation.executor_registry import inventory

ROOT = Path(__file__).resolve().parents[1]


def analyze(record: dict) -> dict:
    decision = record["decision"]
    plan = record["plan_response"]
    slots = plan.get("slots", [])
    candidates = decision["candidate_strategy_pool"]
    unbound = plan.get("unbound", [])
    picked = decision["selected_strategies"]
    reasons = set()
    if decision["action"] == "REQUEST_MISSING_FACTS":
        primary = "MISSING_AUTHORIZED_FACT"
    elif decision["action"] == "HOLD_PUBLISH":
        primary = "REVIEW_REQUIRED"
    elif slots:
        primary = "SLOT_READY"
    elif any(row["reason"] == "NO_APPROVED_SELECTION_RULE" for row in unbound):
        primary = "SLOT_RULE_MISSING"
    elif decision["action"] == "NO_OP":
        primary = "NO_EDIT_NEEDED"
    else:
        primary = "OTHER"
    for item in candidates:
        rejected = item["rejection_reasons"]
        if "DSL_UNKNOWN" in rejected:
            reasons.add("UNKNOWN_PREDICATE")
        if any("LIFECYCLE" in code for code in rejected):
            reasons.add("LIFECYCLE_BLOCKED")
    for item in decision["unselected_strategies"]:
        if item["strategy_id"] == "STR_CORE_0018":
            continue
        if any("BUDGET" in code for code in item["reasons"]):
            reasons.add("BUDGET_BLOCKED")
        if not item["reasons"]:
            reasons.add("STRATEGY_NOT_SELECTED")
    missing_fields = [
        name
        for name, known in decision["feature_availability_mask"].items()
        if not known
    ]
    if missing_fields:
        reasons.add("MISSING_FEATURE")
    statuses = {row["operation_id"]: row["blocked_reasons"] for row in slots}
    operations = [row["operation_id"] for row in slots]
    if "EXECUTOR_UNAVAILABLE" in {
        code for values in statuses.values() for code in values
    }:
        # WP11's archival flags refer to the original registry snapshot.
        runtime = {
            spec.operation_id: spec
            for spec in inventory(
                json.loads(
                    (ROOT / "configs/operations/operations_v1.json").read_text(
                        encoding="utf-8"
                    )
                )
            )
        }
        if any(not runtime[code].supports_offline for code in operations):
            reasons.add("EXECUTOR_MISSING")
    return {
        "article_id": decision["source_article_id"],
        "article_version_id": decision["article_version_id"],
        "industry": record["industry"],
        "article_type": decision["features"].get("F_ART_02"),
        "platform": decision["platform_id"],
        "query_id": decision["query_id"],
        "query_intent": decision["query_intent_type"],
        "original": record["input"],
        "primary_gap": primary,
        "other_evidence": sorted(reasons),
        "expected_price_fact_deficit": record.get("expect_price_recall"),
        "expected_conflict_hold": record.get("expected_hold"),
        "missing_features": missing_fields,
        "facts": {
            "authorized": decision["authorized_fact_ids"],
            "requested": decision["missing_fact_requests"],
        },
        "candidates": candidates,
        "unselected": decision["unselected_strategies"],
        "problem_diagnoses": decision["problem_diagnoses"],
        "selected": picked,
        "solver": decision["solver_status"],
        "action": decision["action"],
        "slot_count": len(slots),
        "archive_slot_flags": statuses,
        "slot_gaps": unbound,
        "generation": "NOT_RUN",
        "verification": "NOT_RUN",
    }


def operation_matrix(research: Path) -> list[dict]:
    definitions = json.loads(
        (ROOT / "configs/operations/operations_v1.json").read_text(encoding="utf-8")
    )
    with (research / "machine_readable/operation_execution_mapping.csv").open(
        encoding="utf-8-sig", newline=""
    ) as file:
        research_rows = {row["operation_id"]: row for row in csv.DictReader(file)}
    slots = {row[0] for row in RECIPES.values()}
    result = []
    for spec in inventory(definitions):
        ref = research_rows[spec.operation_id]
        flags = ["DEFINED"]
        if spec.operation_id in slots:
            flags.append("SLOT_READY")
        if spec.availability_status in {
            "DETERMINISTIC_PROGRAM",
            "TECHNICAL_TICKET",
            "BYTE_IDENTITY",
        }:
            flags.extend(["EXECUTOR_IMPLEMENTED", "DETERMINISTIC_VERIFIED"])
        elif spec.availability_status == "ISOLATED_MOCK":
            flags.append("MOCK_INTEGRATED")
        else:
            flags.append("NOT_AVAILABLE")
        result.append(
            {
                "operation_id": spec.operation_id,
                "research_wave": ref["mvp_wave"],
                "research_executor": ref["shared_executor_id"],
                "research_class": ref["execution_class"],
                "runtime_status": spec.availability_status,
                "flags": flags,
                "real_model_verified": False,
                "production_authorized": spec.supports_production,
            }
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("research", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    corpus = json.loads(args.archive.read_text(encoding="utf-8"))
    rows = [analyze(item) for item in corpus["cases"]]
    assert len(rows) == 30 and len({row["article_version_id"] for row in rows}) == 30
    gaps = Counter(row["primary_gap"] for row in rows)
    counts = {
        "imported": len(rows),
        "all_features_available": sum(not row["missing_features"] for row in rows),
        "any_content_predicate_determined": sum(
            any(
                c["strategy_id"] != "STR_CORE_0018"
                and "UNKNOWN" not in {c["required"], c["excluded"]}
                for c in row["candidates"]
            )
            for row in rows
        ),
        "any_content_strategy_hit": sum(
            any(
                c["strategy_id"] != "STR_CORE_0018" and c["candidate_eligible"]
                for c in row["candidates"]
            )
            for row in rows
        ),
        "any_planning_eligible": sum(
            any(c["planning_eligible"] for c in row["candidates"]) for row in rows
        ),
        "cp_sat_selected": sum(bool(row["selected"]) for row in rows),
        "with_slots": sum(row["slot_count"] > 0 for row in rows),
        "need_edit_confirmed": None,
        "slot_expected_by_selection": sum(bool(row["selected"]) for row in rows),
        "missing_executor_among_slotted": sum(
            "EXECUTOR_MISSING" in row["other_evidence"] for row in rows
        ),
        "generated": "NOT_RUN",
        "verified": "NOT_RUN",
    }
    for name, data in [
        (
            "01_实际优化能力漏斗分析/30篇工程漏斗.json",
            {"counts": counts, "gaps": gaps, "cases": rows},
        ),
        ("02_62项操作执行器状态矩阵/B1基线.json", operation_matrix(args.research)),
    ]:
        output = args.output / name
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(json.dumps({"gaps": gaps, "funnel": counts}, ensure_ascii=True))


if __name__ == "__main__":
    main()
