"""Run an independently frozen 12-family extension of the offline comparison."""

import argparse
from pathlib import Path

from geo.build_strategy import fingerprint
from scripts.build_corpus098 import corpus
from scripts.run_pipeline099 import (
    SELECTED,
    model_arms,
    offline_database,
    selection,
    workbench,
    write,
)

INDUSTRIES = ("ED", "CE", "IN", "SW", "LS", "TR")
STRATA = {15: "standard_page", 18: "table_page"}
PANEL = tuple(f"{industry}{ordinal}" for industry in INDUSTRIES for ordinal in STRATA)
MODEL_TOKEN_LIMIT = 896


def panel():
    assigned = {r["article_id"]: r for r in corpus() if r["article_id"] in PANEL}
    if set(PANEL) & set(SELECTED):
        raise ValueError("development cohort overlap")
    for key in PANEL:
        row = assigned[key]
        if (
            row["partition"] != "test"
            or row["profile"] != STRATA[int(key[-2:])]
            or len(row["queries"]) != 9
        ):
            raise ValueError("frozen panel changed")
    cases = selection(PANEL)
    manifest = {
        "work_package": "BUILD-105",
        "cohort_policy": "FROZEN_TEST_ORDINALS_15_AND_18_BY_INDUSTRY",
        "inference_token_limit": MODEL_TOKEN_LIMIT,
        "cases": [
            {
                "article_id": case["article_id"],
                "industry": case["industry"],
                "stratum": assigned[case["article_id"]]["profile"],
                "source_sha256": case["frozen_source_sha256"],
                "experimental_input_sha256": fingerprint(case["original"]),
                "queries": len(case["queries"]),
                "competitors": sorted(case["competitors"]),
            }
            for case in cases
        ],
        "independent_human_labels": None,
    }
    return cases, manifest


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--manifest-only", action="store_true")
    args = cli.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    cases, manifest = panel()
    write(args.output / "panel-build105.json", manifest)
    if args.manifest_only:
        return
    with offline_database() as db:
        workbench(db, cases)
    write(args.output / "article-runs-private-local.json", cases)
    model = model_arms(
        cases, args.output, max_tokens=MODEL_TOKEN_LIMIT, trusted_queries=True
    )
    write(args.output / "article-runs-private-local.json", cases)
    write(args.output / "model-run-summary.json", model)
    print(model["calls_completed"])


if __name__ == "__main__":
    main()
