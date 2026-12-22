"""Deterministic decision-time observations from bound documents and WP08 facts."""

import re

from geo.strategies.predicates import Signal, Truth


def observe(
    original: str, features: dict, blocks: list[dict], facts: list[dict]
) -> dict:
    supplied = {}
    conclusion = features.get("F_ART_08", {})
    if conclusion.get("status") == "AVAILABLE" and type(conclusion.get("value")) is int:
        supplied["existing_conclusion"] = bool(conclusion["value"])
    if original and blocks:
        # Document-wide lexical observation. It states whether a definition is
        # explicit in the source, without attempting semantic entailment.
        supplied["has_definition"] = bool(
            re.search(r"定义[：:]|是指|定义为|又称为", original)
        )
    if re.search(r"(?m)^\s*#*\s*(合同|官方公告|法定声明|资质证书)\b", original):
        supplied["protected_genre"] = True
    if any(
        row["entity_key"] in original
        and row["numeric_payload"].get("attribute") == "boundary_spec"
        for row in facts
        if row["entity_key"]
    ):
        supplied["requires_boundary"] = True
    return supplied


def target_overlap(left: list[str], right: list[str]) -> bool | None:
    """The WP09 soft relation needs both target scopes before it can be false."""
    return bool(set(left) & set(right)) if left and right else None


def conservative_soft_gate(
    match: Truth, left_eligible: bool, right_eligible: bool
) -> Truth:
    if match == Truth.UNKNOWN and left_eligible and right_eligible:
        return Truth.TRUE
    return match


def overlap_signal(candidates: list[dict]) -> Signal:
    targets = {item["strategy_id"]: item["target_block_ids"] for item in candidates}
    value = target_overlap(
        targets.get("STR_CORE_0001", []), targets.get("STR_CORE_0002", [])
    )
    return Signal(
        value,
        reason="EXACT_WP10_TARGET_INTERSECTION"
        if value is not None
        else "TARGET_UNRESOLVED",
    )
