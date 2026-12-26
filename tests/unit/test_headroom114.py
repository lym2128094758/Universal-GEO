"""Validate measured headroom before selecting statistical denominators."""

import pytest

from scripts.audit_headroom114 import METRIC, measure
from scripts.run_pipeline099 import ARMS


def fixture():
    families, rows = [], []
    for family, baseline in (("ED15", 0.0), ("ED18", 1.0), ("CE15", None)):
        arms = {a: {"status": "WORKBENCH", "retained": "原稿"} for a in ARMS}
        if family == "ED15":
            arms["G07"] |= {
                "status": "GENERATED",
                "candidate": "改稿",
                "independent": "PASS",
            }
        families.append({"article_id": family, "original": "原稿", "arms": arms})
        for arm in ARMS:
            rows.append(
                {
                    "method": "rrf",
                    "split": "paragraph",
                    "budget": 256,
                    "family": family,
                    "query_id": "fact",
                    "arm": arm,
                    METRIC: 0.25 if family == "ED15" and arm == "G07" else baseline,
                }
            )
    return families, rows


def test_headroom_and_changed_candidates_are_measured_on_matched_queries():
    families, rows = fixture()
    [window] = measure(rows, families)
    assert window["baseline_missing"] == 1
    assert window["baseline_coverage_mass"] == {"FLOOR": 1, "CEILING": 1}
    assert window["baseline_positive_headroom_queries"] == 1
    assert window["changed_candidate_only"]["G07"] == {
        "families": 1,
        "queries": 1,
        "positive_headroom_queries": 1,
        "zero_headroom_queries": 0,
        "upward_pairs": 1,
        "downward_pairs": 0,
        "family_mean": 0.25,
        "ci_95": None,
        "interval_scope": "TOO_FEW_VERIFIED_CHANGED_FAMILIES",
    }
    assert window["changed_candidate_only"]["G06"]["family_mean"] is None


def test_incomplete_pairing_is_rejected():
    families, rows = fixture()
    with pytest.raises(ValueError, match="incomplete"):
        measure(rows[:-1], families)
    with pytest.raises(ValueError, match="duplicate"):
        measure(rows + [rows[0]], families)
