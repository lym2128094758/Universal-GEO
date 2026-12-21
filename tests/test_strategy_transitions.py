from uuid import uuid4

import pytest

from geo.domain.state_machines import StrategyLifecycle as S
from geo.domain.state_machines import (
    TransitionEvidence,
    validate_transition,
)


def test_candidate_cannot_skip_lifecycle_gates() -> None:
    with pytest.raises(ValueError, match="Invalid strategy transition"):
        validate_transition(
            S.S2_CANDIDATE_DSL, S.S6_LIVE_RCT_L3, TransitionEvidence(uuid4())
        )


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (S.S3_NOVELTY_AUDIT, S.S4_OFFLINE_L1),
        (S.S4_OFFLINE_L1, S.S5_SIM_RAG_L2),
        (S.S5_SIM_RAG_L2, S.S6_LIVE_RCT_L3),
        (S.S13_DORMANT_ARCHIVE, S.S5_SIM_RAG_L2),
    ],
)
def test_transition_requires_completed_project_evidence(current: S, target: S) -> None:
    with pytest.raises(ValueError, match="Verified project evidence"):
        validate_transition(
            current, target, TransitionEvidence(uuid4(), approval_id=uuid4())
        )


def test_l3_transition_with_matching_evidence() -> None:
    evidence = TransitionEvidence(
        uuid4(),
        l1_result_id=uuid4(),
        l2_result_id=uuid4(),
        l3_result_id=uuid4(),
        l3_preregistration_id=uuid4(),
        approval_id=uuid4(),
    )
    assert (
        validate_transition(S.S5_SIM_RAG_L2, S.S6_LIVE_RCT_L3, evidence)
        is S.S6_LIVE_RCT_L3
    )
