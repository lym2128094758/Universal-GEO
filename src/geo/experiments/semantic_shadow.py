"""Shadow-only bridge for replaying the frozen planner with alternate target scores."""

from collections import Counter
from collections.abc import Mapping, Sequence
from hashlib import sha256

from geo.decision.semantic_diagnostics import TemplateCheck, inspect_targets
from geo.decision.solver_cpsat import Option
from geo.experiments.query_relevance import Hit


def shadow_targets(
    candidate: Option,
    paragraphs: list[tuple[str, str, bool]],
    source_chars: int,
    policy: str,
    ranking: Sequence[Hit],
    identities: Mapping[str, str],
) -> TemplateCheck:
    """Alternate relevance only. Run the existing template, freeze and budget checks."""
    by_hash = {identities[hit.key]: (i, hit.score) for i, hit in enumerate(ranking)}
    counts = Counter()
    choices = []
    for key, body, frozen in paragraphs:
        digest = sha256(body.encode()).hexdigest()
        if digest not in by_hash:
            continue
        index, score = by_hash[digest]
        # The body is a lexical probe for the unchanged single-target safety checks.
        # Its resulting lexical score is discarded, never used as semantic evidence.
        checked = inspect_targets(
            candidate, [(key, body, frozen)], body, source_chars, policy
        )
        counts.update(checked.counts)
        if checked.match is not None:
            choices.append((index, score, checked.match))
    choices.sort(key=lambda row: row[0])
    if not counts["RELATED_PARAGRAPH"]:
        counts["SHADOW_NO_ADMITTED_PARAGRAPH"] += 1
    if len(choices) > 1 and choices[0][1] == choices[1][1]:
        counts["TIED_TOP_PARAGRAPHS"] += 1
        choices.clear()
    selected = None
    if choices:
        index, _, (_, key, changed, added, edit) = choices[0]
        selected = (max(1, 20 - index), key, changed, added, edit)
    return TemplateCheck(
        selected,
        dict(counts),
        tuple(sorted(set(counts) - {"RELATED_PARAGRAPH", "LEGAL_WITHIN_BUDGET"})),
    )
