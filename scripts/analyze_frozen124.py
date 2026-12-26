"""Reanalyze the frozen BUILD-105 primary with versioned family-level inference."""

import argparse
import json
from pathlib import Path

from geo.experiments.paired_research import (
    Pair,
    adjusted_pvalues,
    planning_power,
    report,
)
from scripts.audit_zero_gain116 import frozen_primary
from scripts.run_pipeline099 import ARMS, write

SEED = 124


def load(path):
    families = json.loads(
        (path / "article-runs-private-local.json").read_text(encoding="utf8")
    )
    assigned = frozen_primary(path / "retained-retrieval-pairs.csv")
    verified = frozen_primary(path / "verified-candidate-retrieval-pairs.csv")
    results = {}
    retained_changes = {}
    for arm in ARMS[1:]:
        rows = []
        retained_changes[arm] = sum(
            f["original"] != f["arms"][arm]["retained"] for f in families
        )
        for family in families:
            item = family["arms"][arm]
            original = family["original"]
            candidate_edited = (
                item.get("candidate") is not None
                and item["candidate"] != original
                and (item.get("independent") or item.get("verdict")) == "PASS"
            )
            for question in family["queries"]:
                unit = family["article_id"], question["intent"]
                control = assigned[unit]["G00"]["unique_evidence_coverage"]
                observed = assigned[unit][arm]["unique_evidence_coverage"]
                candidate = (
                    verified[unit][arm]["unique_evidence_coverage"]
                    if candidate_edited
                    else ""
                )
                candidate_control = verified[unit]["G00"]["unique_evidence_coverage"]
                length = len(original)
                disposition = (
                    "VERIFIED_EDIT"
                    if candidate_edited
                    else "FALLBACK"
                    if item.get("candidate") or arm in ("G04", "G05", "G06", "G07")
                    else "UNCHANGED"
                )
                rows.append(
                    Pair(
                        *unit,
                        float(control) if control else None,
                        float(observed) if observed else None,
                        float(candidate) if candidate else None,
                        disposition,
                        family["industry"],
                        "LONG_10000"
                        if length >= 10000
                        else "MEDIUM"
                        if length >= 1200
                        else "SHORT",
                        question["intent"],
                        float(candidate_control) if candidate_control else None,
                    )
                )
        results[arm] = report(rows, seed=SEED)
    return {
        "work_package": "BUILD-124",
        "protocol": "FROZEN_BUILD105_RRF_PARAGRAPH_256",
        "family_count": len(families),
        "question_count": sum(len(f["queries"]) for f in families),
        "unanswered_gold": sum(
            q["answerability"] == "UNANSWERABLE" for f in families for q in f["queries"]
        ),
        "retained_edited_articles_by_arm": retained_changes,
        "primary_holm_assignment": adjusted_pvalues(
            {k: v["assigned"] for k, v in results.items()}
        ),
        "arms": results,
        "preperiod_adjustment": None,
        "baseline_view_mismatches": sum(
            assigned[unit]["G00"]["unique_evidence_coverage"]
            != verified[unit]["G00"]["unique_evidence_coverage"]
            for unit in assigned
        ),
        "equivalence_margin": None,
        "power_assumptions": "PLANNING_SCENARIOS_NOT_FITTED_ON_THE_FROZEN_TEST",
        "power": [
            planning_power(n=n, upward=0.20, downward=0.05, paired_sd=0.35, seed=SEED)
            for n in (12, 30, 60, 120)
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    write(args.receipt, load(args.frozen))


if __name__ == "__main__":
    main()
