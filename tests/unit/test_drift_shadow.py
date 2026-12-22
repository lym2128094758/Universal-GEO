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
