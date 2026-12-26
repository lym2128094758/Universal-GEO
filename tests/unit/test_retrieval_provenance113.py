"""Distinguish selected candidates, fallbacks, and missing observations."""

import csv

import pytest

from scripts.retrieval_compare099 import selected_article
from scripts.run_pipeline099 import ARMS
from scripts.summarize_panel105 import fixed_comparison


@pytest.mark.parametrize(
    ("status", "verdict", "candidate", "expected"),
    [
        ("GENERATED", "PASS", "候选", "VERIFIED_CHANGED"),
        ("GENERATED", "PASS", "原稿", "VERIFIED_UNCHANGED"),
        ("GENERATED", "REVIEW_REQUIRED", "候选", "UNVERIFIED_FALLBACK"),
        ("UNFINISHED", None, "截断", "UNFINISHED_FALLBACK"),
        ("MODEL_HTTP_FAILURE", None, None, "EXECUTION_MISSING_FALLBACK"),
        ("NOT_RUN", None, None, "EXECUTION_MISSING_FALLBACK"),
        ("WORKBENCH", "NO_OP", None, "NO_CANDIDATE_FALLBACK"),
    ],
)
def test_verified_view_retains_selection_provenance(
    status, verdict, candidate, expected
):
    family = {
        "original": "原稿",
        "arms": {
            "G00": {
                "retained": "原稿",
                "candidate": candidate,
                "independent": verdict,
                "status": status,
            }
        },
    }
    text, provenance = selected_article(family, "G00", True)
    assert (text, provenance) == (candidate if verdict == "PASS" else "原稿", expected)
    assert selected_article(family, "G00", False) == ("原稿", "RETAINED")


def test_primary_pairs_and_selection_denominators_stay_separate(tmp_path):
    family = {
        "article_id": "ED15",
        "original": "原稿",
        "arms": {arm: {"retained": "原稿", "status": "WORKBENCH"} for arm in ARMS},
    }
    family["arms"]["G07"] |= {
        "status": "GENERATED",
        "candidate": "候选",
        "independent": "PASS",
    }
    rows = [
        {
            "family": "ED15",
            "arm": arm,
            "query_id": question,
            "method": "rrf",
            "split": "paragraph",
            "budget": 256,
            "platform": "local",
            "unique_evidence_coverage": value,
        }
        for arm in ARMS
        for question, value in (("supported", 0.0), ("unanswerable", None))
    ]
    output = tmp_path / "legacy.csv"

    def write(rows):
        with output.open("w", encoding="utf8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    write(rows)
    strata = {"ED15": "standard_page"}
    results = fixed_comparison(output, strata, [family], verified_candidate=True)
    [actual] = results["selection_ledger"]["G07"]
    assert actual == {
        "selection": "VERIFIED_CHANGED",
        "assigned_families": 1,
        "retrieval_rows": 2,
        "primary_observed_queries": 1,
    }
    assert results["fixed_primary"]["all"]["G07"]["paired_queries"] == 1
    write([row | {"selection_provenance": "unknown"} for row in rows])
    with pytest.raises(ValueError, match="selection provenance changed"):
        fixed_comparison(output, strata, [family], verified_candidate=True)
