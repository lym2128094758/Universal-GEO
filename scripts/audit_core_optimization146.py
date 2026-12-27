"""Separate Studio operation eligibility from frozen DSL and historical execution."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

from geo.build_strategy import catalog
from geo.build_strategy.engine import EDIT
from geo.strategies.predicates import (
    Signal,
    conjunction,
    disjunction,
    evaluate,
    field_registry,
)
from geo.studio.article import analyze
from geo.studio.flow import ALLOWED, choices
from scripts.run_pipeline099 import write

MANUAL_ONLY = {"OP_02B", "OP_03C", "OP_04A", "OP_04C", "OP_05A"}
PRIOR_REAL = {
    "OP_04A": "BUILD-138 EPA 派生",
    "OP_04C": "BUILD-138 EPA 派生",
    "OP_11A": "BUILD-135、141、145 MDN 完整自然文档",
}


def inspect(cases):
    registry = catalog()
    fields = field_registry()
    matrix, historical = [], Counter()
    for row in cases:
        original, query = row["source"], row["query"]
        auto = row["runs"]["A5"]
        for line in auto["proposal"]["actions"]:
            if auto["status"] == "SAVED_V2":
                historical[line["operation"]] += 1
        ir = analyze(original, query)
        feature_values = ir["features"]
        signals = {
            name: Signal(entry["value"], entry["status"], entry.get("reason"))
            for name, spec in fields.items()
            if spec.feature_id
            and not spec.component
            and (entry := feature_values[spec.feature_id]) is not None
        }
        signals["ctx.char_count"] = signals["x_art.char_count"] = Signal(
            len(original), "AVAILABLE"
        )
        state = {
            "text": original,
            "format": "markdown",
            "frozen": [],
            "done": [],
            "edited": [],
            "bindings": {},
        }
        context = {
            "space": "audit146",
            "queries": [query],
            "paused": [],
            "strategies": [],
            "facts": [],
            "mode": "自动推荐",
        }
        events = defaultdict(Counter)
        candidates, rejected = choices(state, context, set(), trace=events)
        for strategy in registry["strategies"]:
            key = strategy["strategy_id"]
            operations = strategy["operation_ids"]
            condition = strategy["definition"]["conditions"]
            predicates = []
            required = conjunction(
                [
                    evaluate(node, signals, fields, predicates)
                    for node in condition["applicable_all"]
                ]
            )
            exclusions = disjunction(
                [
                    evaluate(node, signals, fields, predicates)
                    for node in condition["exclusion_any"]
                ]
            )
            entered = [o for o in operations if o.removeprefix("OP_") in ALLOWED]
            picks = [
                c["operation"] for c in candidates.values() if c["strategy"] == key
            ]
            checked = [o for o in entered if events.get(o)]
            statuses = {
                o: {
                    "events": dict(events.get(o, {})),
                    "last_explicit_reason": rejected.get(o),
                }
                for o in entered
            }
            reason = (
                "CONCRETE_CANDIDATE"
                if picks
                else "NO_AUTOMATIC_BODY_ROUTE"
                if not set(entered) - MANUAL_ONLY
                else "EXPLICIT_CHECKS_WITHOUT_CANDIDATE"
                if checked
                else "NO_MATCHED_SLOT_UNRESOLVED"
            )
            if key == "STR_CORE_0011" and not row["heading_gap"]:
                reason = "NO_HEADING_GAP_NARROW_RULE"
            matrix.append(
                {
                    "family": row["family"],
                    "query": query,
                    "strategy": key,
                    "historical_full_result": auto["status"],
                    "studio_status": reason,
                    "studio_candidates": picks,
                    "studio_checked_ops": checked,
                    "manual_only": sorted(set(entered) & MANUAL_ONLY),
                    "studio_gate_traces": statuses,
                    "parallel_frozen_dsl_required": required,
                    "parallel_frozen_dsl_exclude": exclusions,
                    "frozen_dsl_predicates": [asdict(r) for r in predicates],
                }
            )
    operations = []
    for op in registry["operations"]:
        key, route = op["operation_id"], op["route"]
        available = key.removeprefix("OP_") in ALLOWED
        seen = [r for r in matrix if key in r["studio_checked_ops"]]
        actual = sum(key in row["studio_candidates"] for row in seen)
        operations.append(
            {
                "operation": key,
                "strategy": op["parent_strategy_id"],
                "route": route,
                "registered": True,
                "body_executor": route in EDIT,
                "studio_body_route": available,
                "automatic_mode_eligible": available and key not in MANUAL_ONLY,
                "manual_only": key in MANUAL_ONLY,
                "audited_slot_families": len(seen),
                "audited_candidate_families": actual,
                "studio_live_model_route": False,
                "executor_model_contract": "EXACT_CANDIDATE_ECHO"
                if route == "CONSTRAINED"
                else "",
                "studio_literal_path": key in {"OP_02B", "OP_03C", "OP_05A"},
                "prior_execution": PRIOR_REAL.get(key, ""),
                "audited_saved_natural_families": historical[key],
                "observed_natural_body_change": bool(historical[key]),
                "independent_audit_for_saved_case": bool(historical[key]),
                "independent_positive_utility": "UNESTABLISHED",
                "entry": "geo.studio.flow.choices"
                if available
                else "geo.build_strategy.engine.execute",
            }
        )
    return matrix, operations, historical


def csv_table(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--results", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cases = json.loads(args.source.read_text(encoding="utf8"))
    matrix, ops, historical = inspect(cases)
    write(args.out / "diagnosis-matrix-private-local.json", matrix)
    csv_table(
        args.out / "diagnosis-matrix-private-local.csv",
        [
            r
            | {
                "studio_gate_traces": json.dumps(
                    r["studio_gate_traces"], ensure_ascii=False
                ),
                "frozen_dsl_predicates": json.dumps(
                    r["frozen_dsl_predicates"], ensure_ascii=False
                ),
            }
            for r in matrix
        ],
    )
    aggregate = {
        "independent_article_families": len(cases),
        "strategy_article_checks": len(matrix),
        "historical_formal_changes": dict(historical),
        "candidate_statuses": dict(Counter(r["studio_status"] for r in matrix)),
        "frozen_required_results_observed_separately": dict(
            Counter(r["parallel_frozen_dsl_required"] for r in matrix)
        ),
        "frozen_exclusions_observed_separately": dict(
            Counter(r["parallel_frozen_dsl_exclude"] for r in matrix)
        ),
        "unknown_predicates_by_field": dict(
            Counter(
                pred["field"]
                for row in matrix
                for pred in row["frozen_dsl_predicates"]
                if pred["truth"] == "UNKNOWN"
            )
        ),
        "registered_operations": len(ops),
        "studio_body_routes": sum(o["studio_body_route"] for o in ops),
        "possible_automatic_mode_routes": sum(
            o["automatic_mode_eligible"] for o in ops
        ),
        "distinct_auto_mode_candidate_operations_in_cohort": sorted(
            {op for row in matrix for op in row["studio_candidates"]}
        ),
        "actual_model_semantic_operations_formal": 0,
        "no_op_heading_only_rule": sum(not row["heading_gap"] for row in cases),
    }
    write(args.out / "aggregate.json", aggregate)
    if args.results:
        csv_table(args.results / "core-operation-audit-build146.csv", ops)
        write(args.results / "core-audit-build146.json", aggregate)
    print(aggregate)


if __name__ == "__main__":
    main()
