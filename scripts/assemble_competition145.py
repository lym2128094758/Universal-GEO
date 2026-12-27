"""Regenerate strategy/operation matrices from the frozen registry and measured evidence."""

import argparse
import csv
import json
from pathlib import Path

from geo.build_strategy import catalog


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def csv_output(path, rows):
    with path.open("w", encoding="utf8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", type=Path)
    args = p.parse_args()
    results = args.results
    registry = catalog()
    historic = read(results / "strategy-applicability-build121.json")["strategies"]
    formal = read(results / "competition-single-build141.json")[
        "formal_auto_accepted_operations"
    ]
    historic_links = {
        "OP_04A": ("BUILD-138", "PUBLIC_DERIVED_EPA", "SAVED_REVIEWED_V2"),
        "OP_04C": ("BUILD-138", "PUBLIC_DERIVED_EPA", "SAVED_REVIEWED_V3_NESTED"),
        "OP_11A": ("BUILD-135", "NATURAL_FULL_MDN", "SAVED_REVIEWED_V2"),
    }
    with (results / "operations-build095.csv").open(
        encoding="utf-8-sig", newline=""
    ) as handle:
        before = {r["操作ID"]: r for r in csv.DictReader(handle)}
    operations = []
    for op in registry["operations"]:
        key = op["operation_id"]
        source, cohort, result = historic_links.get(
            key, ("", "", "UNMEASURED_THIS_SPECIALTY")
        )
        operations.append(
            {
                "operation_id": key,
                "strategy_id": op["parent_strategy_id"],
                "name": op["name"],
                "route": op["route"],
                "registered_status": op["implementation_status"],
                "previous_workbench_entry": before[key]["工作台接入"],
                "previous_storage_receipt": before[key]["实际入库证据索引"],
                "prior_specialty_build": source,
                "prior_cohort": cohort,
                "prior_specialty_outcome": result,
                "formal_auto_saved_build141": formal.get(key, 0),
                "independent_citation_improvement_established": False,
            }
        )
    strategies = []
    for strategy in registry["strategies"]:
        key = strategy["strategy_id"]
        records = [row for row in operations if row["strategy_id"] == key]
        strategies.append(
            {
                "strategy_id": key,
                "name": strategy["name"],
                "registered_operations": len(records),
                "historical_cmrc_assigned": historic[key]["assigned_documents"],
                "historical_cmrc_applicable": historic[key]["applicable"],
                "historical_cmrc_verified_candidate": historic[key][
                    "verified_candidate_count"
                ],
                "formal_auto_saved_build141": sum(
                    r["formal_auto_saved_build141"] for r in records
                ),
                "specialty_measurement": (
                    "NESTED_EPA_ORIGINAL_BASELINE_SATURATED"
                    if key == "STR_CORE_0004"
                    else "FORMAL_FULL_ARTICLE_PAIRED"
                    if key == "STR_CORE_0011"
                    else "UNMEASURED_FORMAL_EFFECT"
                ),
                "independent_citation_improvement_established": False,
            }
        )
    csv_output(results / "competition-operation-matrix-build145.csv", operations)
    csv_output(results / "competition-strategy-matrix-build145.csv", strategies)


if __name__ == "__main__":
    main()
