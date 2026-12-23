"""Auditable, versioned context assembly for isolated retrieval evaluation."""

import re
from dataclasses import dataclass
from enum import StrEnum

from geo.document_processing.knowledge_chunking import TOKENS


class Packing(StrEnum):
    STRICT_PREFIX = "STRICT_PREFIX"
    SKIP_OVERSIZED = "SKIP_OVERSIZED"
    TOKEN_TRUNCATION = "TOKEN_TRUNCATION"
    SENTENCE_PACKING = "SENTENCE_PACKING"


class QualifierKind(StrEnum):
    TIME = "time_qualifier"
    LOCATION = "location_qualifier"
    SUBJECT = "subject_qualifier"
    QUANTITY = "quantity"
    UNIT = "unit"
    CONDITION = "condition"
    NEGATION = "negation"
    SCOPE = "scope"
    EXCEPTION = "exception"
    POPULATION = "statistical_population"


@dataclass(frozen=True)
class Span:
    id: str
    byte_start: int
    byte_end: int
    kind: QualifierKind | None = None


@dataclass(frozen=True)
class Passage:
    id: str
    text: str
    facts: tuple[Span, ...] = ()
    qualifiers: tuple[Span, ...] = ()
    role: str = "unknown"
    source_byte_start: int | None = None


def pack(passages: list[Passage], budget: int, policy: Packing) -> dict:
    if budget <= 0 or len({p.id for p in passages}) != len(passages):
        raise ValueError("Expected positive budget and unique ranked passages.")
    remaining = budget
    stopped = False
    trace = []
    facts: dict[str, set[str]] = {
        "target_url": set(),
        "source_family": set(),
        "brand_scope": set(),
    }
    qualifiers: set[str] = set()
    for item in passages:
        marks = list(TOKENS.finditer(item.text))
        raw = item.text.encode()
        refs = (*item.facts, *item.qualifiers)
        if any(not 0 <= span.byte_start < span.byte_end <= len(raw) for span in refs):
            raise ValueError("Evidence span is outside the passage.")
        end = len(raw)
        used = len(marks)
        reason = "FULL"
        if stopped or remaining == 0:
            end, used, reason = (
                0,
                0,
                "PREFIX_STOPPED" if stopped else "BUDGET_EXHAUSTED",
            )
        elif used > remaining:
            if policy in {Packing.SKIP_OVERSIZED, Packing.STRICT_PREFIX}:
                end, used, reason = 0, 0, "OVERSIZED"
                stopped = policy == Packing.STRICT_PREFIX
            else:
                stop = marks[remaining - 1].end()
                if policy == Packing.SENTENCE_PACKING:
                    breaks = [
                        match.end()
                        for match in re.finditer(r"[。！？!?\n]", item.text[:stop])
                    ]
                    stop = breaks[-1] if breaks else 0
                    reason = "SENTENCE_PREFIX" if stop else "NO_COMPLETE_SENTENCE_FITS"
                else:
                    reason = "TOKEN_PREFIX"
                used = len(TOKENS.findall(item.text[:stop]))
                end = len(item.text[:stop].encode())
        remaining -= used
        visible_facts = {s.id for s in item.facts if end >= s.byte_end}
        kept = {s.id for s in item.qualifiers if end >= s.byte_end}
        qualifiers.update(kept)
        if item.role == "target":
            facts["target_url"].update(visible_facts)
        if item.role in {"target", "repost"}:
            facts["source_family"].update(visible_facts)
        if item.role in {"target", "repost", "same_brand"}:
            facts["brand_scope"].update(visible_facts)
        trace.append(
            {
                "passage_id": item.id,
                "role": item.role,
                "reason": reason,
                "input_tokens": len(marks),
                "loaded_tokens": used,
                "passage_byte_span": [0, end] if end else None,
                "source_byte_span": [
                    item.source_byte_start,
                    item.source_byte_start + end,
                ]
                if end and item.source_byte_start is not None
                else None,
                "truncation_byte": end if 0 < end < len(raw) else None,
                "complete_fact_ids": sorted(visible_facts),
                "complete_qualifier_ids": sorted(kept),
                "lost_qualifier_ids": sorted({s.id for s in item.qualifiers} - kept),
            }
        )
    return {
        "version": "geo-exec001-context-v1",
        "policy": policy.value,
        "budget": budget,
        "used": budget - remaining,
        "utilization": (budget - remaining) / budget,
        "contribution": {k: sorted(v) for k, v in facts.items()},
        "qualifiers": sorted(qualifiers),
        "trace": trace,
    }
