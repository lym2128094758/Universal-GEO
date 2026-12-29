from uuid import UUID

import pytest

from geo.domain.state_machines import S, TransitionEvidence
from scripts.bt4_gain_lifecycle import (
    detectors,
    reactivation,
    review,
    rollback,
    simulate,
)


def test_both_cusum_directions_and_recovery():
    for value in (0.2, 0.8):
        assert detectors([0.5] * 20 + [value] * 10)["CUSUM"]
    ledger, summary = simulate(4)
    assert len(ledger) == 60 and len(summary) == 15
    assert all(x["delay"] is None for x in ledger if x["scenario"] == "stable")


def test_reactivation_requires_approval_and_reverification():
    key = UUID(int=1)
    with pytest.raises(ValueError):
        reactivation(TransitionEvidence(key, approval_id=key, l3_confirmation_id=key))
    assert (
        reactivation(
            TransitionEvidence(
                key, approval_id=key, l3_confirmation_id=key, reverification_id=key
            )
        )
        == S.S7_CONDITIONAL_CANARY
    )
    result = review(
        scope="test",
        age_days=30,
        ttl=30,
        observed_version="2",
        expected_version="1",
        gains=[-1],
        incidents=1,
        alarm=True,
    )
    assert (
        result["pause_recommended"]
        and len(result["reasons"]) == 5
        and not result["production_update"]
    )
    with pytest.raises(ValueError):
        rollback([("v1", 0.1)], 0, "review")
    assert rollback([("v1", 0.1), ("v2", 0.9)], 0, "review")["restored_weight"] == 0.1
