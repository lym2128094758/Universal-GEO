"""Research-only evidence coverage with stable source IDs and explicit undefined states."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

NAMESPACE = "geo-exp002-source-evidence-v1"


class State(StrEnum):
    MEASURED = "MEASURED"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNKNOWN = "UNKNOWN"
    NOT_RUN = "NOT_RUN"
    MISSING = "MISSING"


@dataclass(frozen=True)
class Evidence:
    chunk_id: str
    tokens: int
    facts: frozenset[str] = frozenset()
    qualifiers: frozenset[str] = frozenset()
    wrong_entities: frozenset[str] = frozenset()
    contradictions: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Reference:
    required: frozenset[str]
    qualifiers: frozenset[str] = frozenset()
    original_retrieved: frozenset[str] = frozenset()
    external_required: bool = False
    label_state: State = State.MEASURED
    contradiction_labels_available: bool = False


def value(n: int, d: int, empty: State = State.NOT_APPLICABLE) -> dict:
    return {
        "value": n / d if d else None,
        "state": State.MEASURED if d else empty,
        "numerator": n,
        "denominator": d,
    }


def evaluate(
    hits: Sequence[Evidence] | None, ref: Reference, *, k: int, budget: int
) -> dict:
    if k < 1 or budget < 1:
        raise ValueError("Positive rank and context budgets are required.")
    if hits is not None and (
        len({h.chunk_id for h in hits}) != len(hits) or any(h.tokens <= 0 for h in hits)
    ):
        raise ValueError(
            "Every ranked chunk must appear once and have a positive token count."
        )
    top = list(hits or ())[:k]
    packed = []
    used = 0
    for hit in hits or ():
        if used + hit.tokens > budget:
            break
        used += hit.tokens
        packed.append(hit)
    facts = set().union(*(h.facts for h in top))
    covered = facts & ref.required
    qualifiers = set().union(*(h.qualifiers for h in top))
    mentions = sum(len(h.facts & ref.required) for h in top)
    wrong = sum(len(h.wrong_entities) for h in top)
    conflicts = set().union(*(h.contradictions for h in top))
    budget_facts = set().union(*(h.facts for h in packed)) & ref.required
    result = {
        "fact_coverage": value(len(covered), len(ref.required)),
        "complete_answer": value(
            int(covered == ref.required),
            int(bool(ref.required) and not ref.external_required),
        ),
        "evidence_redundancy": value(mentions - len(covered), mentions),
        "qualifier_coverage": value(
            len(ref.qualifiers & qualifiers), len(ref.qualifiers)
        ),
        "wrong_entity_rate": value(wrong, wrong + sum(len(h.facts) for h in top)),
        "evidence_density": value(len(covered), sum(h.tokens for h in top)),
        "original_retention": value(
            len(ref.original_retrieved & facts), len(ref.original_retrieved)
        ),
        "contradictory_evidence": value(int(bool(conflicts)), 1)
        if conflicts or ref.contradiction_labels_available
        else value(0, 0, State.UNKNOWN),
        # This is a retrieval risk flag, not a claim that an answer was generated.
        "unsupported_answer_risk": value(
            int(bool(facts or wrong or conflicts)), int(ref.external_required)
        ),
        "fact_coverage_context_budget": value(len(budget_facts), len(ref.required)),
    }
    if hits is None or ref.label_state != State.MEASURED:
        state = ref.label_state if ref.label_state != State.MEASURED else State.MISSING
        result = {key: value(0, 0, state) for key in result}
    return {
        "namespace": NAMESPACE,
        "k": k,
        "budget": budget,
        "packed_tokens": used,
        "covered_ids": sorted(covered),
        "metrics": result,
    }
