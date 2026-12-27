"""Propose a risk-control research card only when independent paired failures recur."""

import argparse
import json
from collections import Counter
from pathlib import Path

from geo.build_strategy import catalog
from geo.strategies.predicates import field_registry, validate_predicates
from scripts.run_pipeline099 import write


def analyze(records):
    rows = []
    for record in records:
        losses = [
            r
            for r in record["legal"]
            if r["gold_coverage"] < record["original_observation"]
        ]
        if losses:
            rows.append(
                {
                    "family": record["case"]["family"],
                    "failed_candidates": len(losses),
                    "selected_loss": record["selected_observation"]
                    < record["original_observation"],
                }
            )
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    data = json.loads(args.input.read_text(encoding="utf8"))
    cases = analyze(data)
    current = catalog()
    predecessor = "OP_11C"
    comparison = next(
        row for row in current["operations"] if row["operation_id"] == predecessor
    )
    predicate = {"op": "GE", "field": "ctx.char_count", "value": 55}
    validate_predicates([predicate], field_registry())
    card = {
        "research_identifier": "RESEARCH_RETRIEVAL_RETENTION_CHECK",
        "registered_strategy": False,
        "promotion": "PENDING_FROZEN_TEST",
        "nearest_operation": predecessor,
        "nearest_operation_route": comparison["route"],
        "scope": "candidate selection after exact source-reordered formatting",
        "observed_departure": "same two-character format edit can remove observed context support in sparse retrieval",
        "independent_source_families_with_loss": len({r["family"] for r in cases}),
        "hypothesis": "enforce predeclared evidence retention before recommending a layout improvement",
        "dsl_compatibility_placeholder": predicate,
        "gate_predicate_not_proven": True,
        "scope_suggested_only": True,
        "benefit_validation": "new-source experiment, blinded candidate selection and fixed source evidence are required",
    }
    args.out.mkdir(parents=True, exist_ok=True)
    write(args.out / "candidate-family-evidence-private-local.json", cases)
    result = {
        "input_natural_families": len(data),
        "recurrence": dict(Counter(str(r["selected_loss"]) for r in cases)),
        "research_cards": [card] if len(cases) >= 2 else [],
        "formal_registry_writes": 0,
    }
    write(args.out / "aggregate.json", result)
    if args.aggregate:
        write(args.aggregate, result)
    print(json.dumps({"incidents": len(cases), "cards": len(result["research_cards"])}))


if __name__ == "__main__":
    main()
