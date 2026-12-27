"""Independent edit opportunities for the Studio diagnosis view."""

from collections import defaultdict
from hashlib import sha256

from geo.studio.intelligence import SPECS


def _id(*fields):
    return sha256("\0".join(map(str, fields)).encode()).hexdigest()


def opportunities(report, *, candidate_picks=(), facts=(), frozen=(), global_blocks=()):
    """Facts and executable candidates must be resolved by the server."""
    output = []
    candidate_picks = tuple(candidate_picks)
    fact_blocks = defaultdict(list)
    for fact in facts:
        fact_blocks[fact.get("kind")].append(fact)
    for signal in report["signals"]:
        kind = signal["problem_type"]
        _, strategy, operations, classification = SPECS[kind]
        start, end = signal["position"]
        block = signal["target_block_id"]
        resolved = [
            r
            for r in candidate_picks
            if r["operation"] in operations and start <= r["start"] < end
        ]
        bindings = [
            f["fact_id"]
            for kind in signal["required_facts"]
            for f in fact_blocks[kind]
            if f.get("authorized") is True
            and f.get("active") is True
            and f["subject"] in signal["evidence"]
        ]
        blockers = list(global_blocks)
        protected = [[lo, hi] for lo, hi in frozen if start < hi and lo < end]
        if protected:
            blockers.append("FROZEN_SCOPE")
        if classification == "AUTHORIZED_ENHANCEMENT" and not bindings:
            blockers.append("MISSING_BOUND_AUTHORIZED_FACT")
        if classification == "FACT_REQUEST":
            blockers.append("HUMAN_SOURCE_REVIEW_REQUIRED")
        if classification == "SOURCE_SEMANTIC":
            blockers.append("INDEPENDENT_SEMANTIC_REVIEW_REQUIRED")
        if classification == "SOURCE_REORGANIZE" and not resolved:
            blockers.append("NO_FORMAL_EXECUTABLE_SLOT")
        query_group = signal["queries"]
        output.append(
            {
                "opportunity_id": _id(
                    report["article_version_id"], block, kind, query_group
                ),
                "article_version_id": report["article_version_id"],
                "query_cluster_id": _id(*query_group) if query_group else None,
                "queries": query_group,
                "query_ids": [_id(q) for q in query_group],
                "target_block_ids": [block],
                "target_sentences": [],
                "evidence_ids": [_id(report["source_sha256"], start, end)],
                "problem_type": kind,
                "original_evidence": signal["evidence"],
                "candidate_strategies": [strategy],
                "candidate_operations": list(operations),
                "required_facts": signal["required_facts"],
                "available_information": {
                    "source_span": [start, end],
                    "authorized_fact_ids": bindings,
                },
                "missing_information": signal["required_facts"] if not bindings else [],
                "fact_binding_ids": bindings,
                "editable_scope": [start, end],
                "protected_scope": protected,
                "uncertainty": {
                    "formal_slot_observed": bool(resolved),
                    "semantic_adjudication": None,
                },
                "expected_benefit": {
                    "class": "EDIT_OPPORTUNITY_HYPOTHESIS",
                    "measured": None,
                },
                "risk": signal["severity"],
                "estimated_cost": {"source_characters": end - start, "tokens": None},
                "confidence": signal["confidence"],
                "dependencies": [],
                "conflicts": [],
                "blocking_reasons": blockers,
                "directly_editable": bool(resolved and not blockers),
                "candidate_ids": [r["id"] for r in resolved],
                "class": classification,
            }
        )
    by_block = defaultdict(list)
    for group in output:
        by_block[group["target_block_ids"][0]].append(group)
    for members in by_block.values():
        for group in members:
            group["conflicts"] = [
                other["opportunity_id"] for other in members if other is not group
            ]
    return output
