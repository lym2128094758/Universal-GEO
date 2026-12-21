"""策略生命周期的 V1.0 状态词表。"""

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class StrategyLifecycle(StrEnum):
    S0_LATENT_PATTERN = "S0_LATENT_PATTERN"
    S1_HYPOTHESIS = "S1_HYPOTHESIS"
    S2_CANDIDATE_DSL = "S2_CANDIDATE_DSL"
    S3_NOVELTY_AUDIT = "S3_NOVELTY_AUDIT"
    S4_OFFLINE_L1 = "S4_OFFLINE_L1"
    S5_SIM_RAG_L2 = "S5_SIM_RAG_L2"
    S6_LIVE_RCT_L3 = "S6_LIVE_RCT_L3"
    S7_CONDITIONAL_CANARY = "S7_CONDITIONAL_CANARY"
    S8_PRODUCTION = "S8_PRODUCTION"
    S9_MONITORING = "S9_MONITORING"
    S10_DECAY_ALERT = "S10_DECAY_ALERT"
    S11_REVERIFY_OR_REVISE = "S11_REVERIFY_OR_REVISE"
    S12_RETIRED_NEGATIVE = "S12_RETIRED_NEGATIVE"
    S13_DORMANT_ARCHIVE = "S13_DORMANT_ARCHIVE"


S = StrategyLifecycle
TRANSITIONS = {
    S.S0_LATENT_PATTERN: frozenset({S.S1_HYPOTHESIS}),
    S.S1_HYPOTHESIS: frozenset({S.S2_CANDIDATE_DSL}),
    S.S2_CANDIDATE_DSL: frozenset({S.S3_NOVELTY_AUDIT}),
    S.S3_NOVELTY_AUDIT: frozenset({S.S4_OFFLINE_L1, S.S12_RETIRED_NEGATIVE}),
    S.S4_OFFLINE_L1: frozenset({S.S5_SIM_RAG_L2, S.S12_RETIRED_NEGATIVE}),
    S.S5_SIM_RAG_L2: frozenset({S.S6_LIVE_RCT_L3, S.S12_RETIRED_NEGATIVE}),
    S.S6_LIVE_RCT_L3: frozenset({S.S7_CONDITIONAL_CANARY, S.S12_RETIRED_NEGATIVE}),
    S.S7_CONDITIONAL_CANARY: frozenset({S.S8_PRODUCTION, S.S11_REVERIFY_OR_REVISE}),
    S.S8_PRODUCTION: frozenset({S.S9_MONITORING}),
    S.S9_MONITORING: frozenset({S.S10_DECAY_ALERT}),
    S.S10_DECAY_ALERT: frozenset({S.S11_REVERIFY_OR_REVISE}),
    S.S11_REVERIFY_OR_REVISE: frozenset(
        {
            S.S7_CONDITIONAL_CANARY,
            S.S8_PRODUCTION,
            S.S12_RETIRED_NEGATIVE,
            S.S13_DORMANT_ARCHIVE,
        }
    ),
    S.S12_RETIRED_NEGATIVE: frozenset(),
    S.S13_DORMANT_ARCHIVE: frozenset({S.S5_SIM_RAG_L2}),
}


@dataclass(frozen=True)
class TransitionEvidence:
    """References to evidence verified for the specific strategy version by the caller."""

    decision_id: UUID
    l1_result_id: UUID | None = None
    l2_result_id: UUID | None = None
    l3_result_id: UUID | None = None
    l3_confirmation_id: UUID | None = None
    l3_preregistration_id: UUID | None = None
    approval_id: UUID | None = None
    replication_id: UUID | None = None
    reverification_id: UUID | None = None


def validate_transition(
    current: StrategyLifecycle, target: StrategyLifecycle, evidence: TransitionEvidence
) -> StrategyLifecycle:
    """Check a graph edge and the project's completed-experiment requirements."""
    if target not in TRANSITIONS[current]:
        raise ValueError(f"Invalid strategy transition: {current} -> {target}")

    required_by_target = {
        S.S4_OFFLINE_L1: (evidence.l1_result_id, evidence.approval_id),
        S.S5_SIM_RAG_L2: (evidence.l1_result_id, evidence.l2_result_id),
        S.S6_LIVE_RCT_L3: (
            evidence.l1_result_id,
            evidence.l2_result_id,
            evidence.l3_result_id,
            evidence.l3_preregistration_id,
            evidence.approval_id,
        ),
        S.S7_CONDITIONAL_CANARY: (evidence.l3_confirmation_id, evidence.approval_id),
        S.S8_PRODUCTION: (evidence.replication_id, evidence.approval_id),
    }
    required = required_by_target.get(target, ())
    if current == S.S11_REVERIFY_OR_REVISE and target in {
        S.S7_CONDITIONAL_CANARY,
        S.S8_PRODUCTION,
    }:
        required = (*required, evidence.reverification_id)
    if any(reference is None for reference in required):
        raise ValueError(f"Verified project evidence required for {target}")
    return target
