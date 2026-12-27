"""Join registered operation types to measured execution and effect provenance."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from geo.build_strategy import catalog
from geo.build_strategy.engine import EDIT
from scripts.run_pipeline099 import write


def rows(history):
    operations = catalog()["operations"]
    receipt = {r["operation"]: r for r in history}
    for op in operations:
        key = op["operation_id"]
        previous = receipt[key]
        route = op["route"]
        connected = previous["studio_body_route"] == "True"
        observed = previous["observed_natural_body_change"] == "True"
        labels = ["REGISTERED"]
        if route in {"DIAGNOSIS", "FACT_REVIEW", "QUALITY"}:
            labels.append("DETECTOR_ONLY")
        if previous["manual_only"] == "True":
            labels.append("MANUAL_ONLY")
        if route in {"DETERMINISTIC", "MOVE", "SUPPLEMENT"}:
            labels.append("DETERMINISTIC_EXECUTOR")
        if route == "CONSTRAINED":
            labels.append("MODEL_CONTRACT_EXACT_OPTION")
            if not connected:
                labels.append("RESEARCH_ONLY")
        if connected:
            labels.append("WORKBENCH_CONNECTED")
        if observed:
            labels.append("INTEGRATION_VERIFIED")
        yield {
            "operation": key,
            "strategy": op["parent_strategy_id"],
            "route": route,
            "execution_states": ";".join(labels),
            "registered_body_edit_executor": route in EDIT,
            "workbench_body_route": connected,
            "automatic_candidate_eligible": previous["automatic_mode_eligible"]
            == "True",
            "observed_workbench_candidate_families": int(
                previous["audited_candidate_families"]
            ),
            "observed_saved_real_natural_families": int(
                previous["audited_saved_natural_families"]
            ),
            "live_generation_in_registered_studio_route": False,
            "verified_benefit": False,
            "approval_for_real_platform": False,
            "source": "BUILD-146 exact map + live registry",
        }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("prior", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    with args.prior.open(encoding="utf-8-sig", newline="") as handle:
        records = list(rows(csv.DictReader(handle)))
    assert len(records) == 62 and len({r["strategy"] for r in records}) == 18
    with args.out.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    summary = {
        "operations": 62,
        "strategies": 18,
        "route_counts": dict(Counter(r["route"] for r in records)),
        "registered_body_edit_executor": sum(
            r["registered_body_edit_executor"] for r in records
        ),
        "studio_body_route": sum(r["workbench_body_route"] for r in records),
        "automatic_candidate_eligible": sum(
            r["automatic_candidate_eligible"] for r in records
        ),
        "automatic_candidate_strategies": len(
            {r["strategy"] for r in records if r["automatic_candidate_eligible"]}
        ),
        "audited_natural_saved_operations": sum(
            bool(r["observed_saved_real_natural_families"]) for r in records
        ),
        "established_registered_strategy_gain": 0,
        "live_registered_model_semantic_ops": 0,
    }
    if args.aggregate:
        write(args.aggregate, summary)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
