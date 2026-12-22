"""Read-only diagnostic counters for the existing closed semantic templates."""

from collections import Counter
from dataclasses import dataclass

from geo.decision.solver_cpsat import Option
from geo.generation.patch_engine import measure
from geo.generation.semantic_templates import SAFE_TEXT, overlap, variants


@dataclass(frozen=True)
class TemplateCheck:
    match: tuple[int, str, int, int, int] | None
    counts: dict[str, int]
    reasons: tuple[str, ...]


def inspect_targets(
    candidate: Option,
    paragraphs: list[tuple[str, str, bool]],
    query: str,
    source_chars: int,
    policy: str,
) -> TemplateCheck:
    counts = Counter()
    choices = []
    for key, body, frozen in paragraphs:
        score = overlap(query, body)
        if not score:
            continue
        counts["RELATED_PARAGRAPH"] += 1
        forms = variants(candidate.strategy_id, body, policy)
        if frozen:
            counts["FROZEN_RANGE_CONFLICT"] += 1
        elif SAFE_TEXT.search(body) or len(body) > 4096 or body.strip() != body:
            counts["TEMPLATE_FORMAT_UNSUPPORTED"] += 1
        elif body.startswith(("原文结论摘录：", "原文适用边界：", "原文摘录：")) or (
            candidate.strategy_id == "STR_CORE_0001"
            and body.startswith(("结论：", "结论:"))
        ):
            counts["ALREADY_SATISFIED_MARKER"] += 1
            # The marker has no authority over planning. Keep original variant logic.
            if forms:
                _apply(
                    candidate, forms, choices, counts, key, body, score, source_chars
                )
        elif not forms:
            counts["NO_LEGAL_VARIANT"] += 1
            counts["SEMANTIC_EVIDENCE_UNPROVEN"] += 1
        else:
            _apply(candidate, forms, choices, counts, key, body, score, source_chars)
    choices.sort(key=lambda row: -row[0])
    if not counts["RELATED_PARAGRAPH"]:
        counts["NO_RELEVANT_PARAGRAPH"] += 1
    if len(choices) > 1 and choices[0][0] == choices[1][0]:
        counts["TIED_TOP_PARAGRAPHS"] += 1
        choices.clear()
    return TemplateCheck(
        choices[0] if choices else None,
        dict(counts),
        tuple(
            sorted(
                key
                for key in counts
                if key not in {"RELATED_PARAGRAPH", "LEGAL_WITHIN_BUDGET"}
            )
        ),
    )


def _apply(candidate, forms, choices, counts, key, body, score, source_chars):
    amounts = [measure(body, form) for form in forms]
    added = max(a.added for a in amounts)
    changed = max(a.changed for a in amounts)
    edit = (changed * 10000 + source_chars - 1) // source_chars
    if edit <= candidate.edit and added <= candidate.added:
        choices.append((score, key, changed, added, edit))
        counts["LEGAL_WITHIN_BUDGET"] += 1
    else:
        counts["SLOT_BUDGET_INSUFFICIENT"] += 1
