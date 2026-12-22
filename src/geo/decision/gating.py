"""Frozen action vocabulary and deterministic routing priorities."""

from dataclasses import dataclass
from typing import Literal

from geo.shared.contracts.enums import ActionType

Mode = Literal["OFFLINE_SIMULATION", "CONTROLLED_EXPERIMENT", "PRODUCTION"]

PRIORITY = (
    ActionType.HOLD_PUBLISH,
    ActionType.REJECT_UNRECOVERABLE,
    ActionType.AX_FIX_ONLY,
    ActionType.REQUEST_MISSING_FACTS,
    ActionType.NO_OP,
    ActionType.RETARGET_TOPIC,
    ActionType.SPLIT_ARTICLES,
    ActionType.CHANGE_FORMAT,
    ActionType.FULL_RESTRUCTURE,
    ActionType.INJECT_FACTS,
    ActionType.ADJUST_ORG,
    ActionType.MICRO_EDIT,
    ActionType.MERGE_AND_DERIVE,
)


@dataclass(frozen=True)
class Disposition:
    action: ActionType
    reason: str


def preflight(
    *,
    corrupt: bool,
    disputed: bool,
    all_facts_expired: bool,
    ax: int | None,
    freeze_ratio: float,
    facts_missing: bool,
    profile: dict,
) -> Disposition | None:
    if disputed or all_facts_expired:
        return Disposition(
            ActionType.HOLD_PUBLISH, "FACT_CONFLICT_OR_ALL_FACTS_EXPIRED"
        )
    if (
        corrupt
        or freeze_ratio >= 0.95
        or profile.get("critical_context_missing") is True
    ):
        return Disposition(
            ActionType.REJECT_UNRECOVERABLE, "SOURCE_INTEGRITY_OR_UNEDITABLE"
        )
    if ax == 0:
        return Disposition(ActionType.AX_FIX_ONLY, "OBSERVED_AX_BLOCKED")
    if facts_missing:
        return Disposition(
            ActionType.REQUEST_MISSING_FACTS, "CORE_AUTHORIZED_FACTS_MISSING"
        )
    if profile.get("high_traffic") is True and profile.get("stable_citations") is True:
        return Disposition(ActionType.NO_OP, "STABLE_HIGH_VALUE_ASSET")
    for key, action in (
        ("topic_mismatch", ActionType.RETARGET_TOPIC),
        ("multiple_intents", ActionType.SPLIT_ARTICLES),
        ("format_mismatch", ActionType.CHANGE_FORMAT),
    ):
        if profile.get(key) is True:
            return Disposition(action, "STRUCTURAL_REVIEW_REQUIRED")
    return None


def finish(selected: list[str], solver: dict, profile: dict) -> Disposition:
    if solver["status"] not in {"OPTIMAL", "FEASIBLE"}:
        return Disposition(ActionType.HOLD_PUBLISH, "SOLVER_" + solver["status"])
    if not selected or (solver["objective"] is not None and solver["objective"] <= 0):
        if solver["status"] == "FEASIBLE":
            return Disposition(
                ActionType.HOLD_PUBLISH, "SOLVER_NON_POSITIVITY_UNPROVEN"
            )
        reason = (
            "NO_OP_EMPTY" if solver.get("eligible_count") == 0 else "NO_OP_NON_POSITIVE"
        )
        return Disposition(ActionType.NO_OP, reason)
    if (
        profile.get("validated_zero_traffic") is True
        and profile.get("restructure_needed") is True
        and profile.get("high_traffic") is not True
    ):
        return Disposition(
            ActionType.FULL_RESTRUCTURE, "ZERO_TRAFFIC_RESTRUCTURE_REVIEW"
        )
    if {"STR_CORE_0013", "STR_CORE_0017"} & set(selected):
        return Disposition(ActionType.INJECT_FACTS, "FACT_STRATEGY_SELECTED")
    if {
        "STR_CORE_0001",
        "STR_CORE_0002",
        "STR_CORE_0004",
        "STR_CORE_0011",
        "STR_CORE_0014",
    } & set(selected):
        return Disposition(ActionType.ADJUST_ORG, "STRUCTURAL_STRATEGY_SELECTED")
    if profile.get("merge_validated") is True:
        return Disposition(ActionType.MERGE_AND_DERIVE, "MULTI_SOURCE_REVIEW_REQUIRED")
    if solver.get("selected_edit_basis_points", 0) > 1500:
        return Disposition(ActionType.HOLD_PUBLISH, "MICRO_EDIT_LIMIT_REQUIRES_REVIEW")
    return Disposition(ActionType.MICRO_EDIT, "LOCAL_STRATEGY_SELECTED")
