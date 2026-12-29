"""Failure-path and denominator checks for the historical comparison ledger."""

from pathlib import Path

import pytest

from scripts.bt3_gain_stats import cases, classify, exposure_checks, observations, pairs

ROOT = Path("research/review/core-breakthrough003")


def test_no_change_or_empty_metric_cannot_claim_discrimination():
    assert all(v is None for v in classify([], []).values())
    tied = classify([0, 0, 0], [0, 0, 0])
    assert all(v is None for v in tied.values())
    result = classify([1, -1, 0, 1], [1, 1, -1, 0])
    assert result["direction"] == pytest.approx(1 / 3)
    assert result["positive_recall"] == 0.5
    assert result["negative_recall"] == 0


def test_fixed_inputs_and_no_alias_double_counting():
    rows = observations(ROOT)
    assert len(list(pairs(rows))) == 2072
    assert len(list(pairs([r for r in rows if r["eligible"]]))) == 1046
    x, y, z = cases(ROOT, rows)
    assert x["proxy"] < 0 and y["proxy"] > 0 and z["proxy"] == 0
    assert [r["adopted_short"] for r in (x, y, z)] == [1, 0, 1]
    assert y["same_prompt"] and not x["same_prompt"]
    assert z["hit_original"] == 0 and z["hit_short"] == 1


def test_same_budget_engine_reversal_is_a_retrieval_only_endpoint():
    rows = exposure_checks(ROOT)
    assert len(rows) == 490
    (reversal,) = [r for r in rows if r["reversal"]]
    assert (reversal["family"], reversal["budget"], reversal["engine"]) == (
        "F160",
        "256",
        "GE-04",
    )
    assert not any("adopted" in r for r in rows)
