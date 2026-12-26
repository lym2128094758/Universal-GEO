import pytest

from geo.strategies.drift_shadow import assess_drift


@pytest.mark.parametrize(
    ("loss", "control", "status", "recovered"),
    [
        ([0] * 80, [0] * 80, "NO_ALERT", False),
        ([0] * 40 + [1.5] * 40, [0] * 80, "REVIEW_SUGGESTED", False),
        ([0] * 40 + [k / 30 for k in range(40)], [0] * 80, "REVIEW_SUGGESTED", False),
        ([0] * 40 + [2] + [0] * 39, [0] * 80, "NO_ALERT", False),
        ([0] * 40 + [2] * 40, [0] * 40 + [2] * 40, "NO_ALERT", False),
        ([None] * 70 + [2] * 10, [0] * 80, "INSUFFICIENT_EVIDENCE", False),
        ([0] * 40 + [2] * 20 + [0] * 20, [0] * 80, "REVIEW_SUGGESTED", True),
        ([0] * 40 + [-1.5] * 40, [0] * 80, "NO_ALERT", False),
    ],
)
def test_separate_paired_scenarios(loss, control, status, recovered):
    result = assess_drift(loss, control)
    assert result.status == status
    assert result.recovered == recovered


@pytest.mark.parametrize(
    ("tail", "recovered"),
    [
        ([0, None] * 5, False),
        ([0] * 5 + [None], False),
        ([0, None] * 5 + [0] * 4, False),
        ([0, None] * 5 + [0] * 5, True),
    ],
)
def test_recovery_needs_contiguous_complete_pairs(tail, recovered):
    counts = [0] * 30 + [2] * 20 + tail
    result = assess_drift(counts, [0] * len(counts))
    assert result.status == "REVIEW_SUGGESTED"
    assert result.observed == sum(n is not None for n in counts)
    assert result.recovered is recovered
