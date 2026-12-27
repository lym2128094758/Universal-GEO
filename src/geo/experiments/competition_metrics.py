"""Local competition outcomes with explicit relevance and adjudication boundaries."""

from collections import Counter
from difflib import SequenceMatcher

from geo.experiments.pilot001 import ranking_summary

VERSION = "competition-local-metrics-v1"
FROZEN_REFERENCE = {
    "local_target_citation": ("M04", "M05"),
    "first_target_citation": ("M06",),
    "answer_anchor_fraction": ("M08", "M10"),
    "literal_quote_integrity": ("M09",),
    "reviewed_entity_accuracy": ("M03",),
    "reviewed_factual_error_rate": ("M08", "M12"),
}


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def document_rankings(chunk_ranking):
    return list(dict.fromkeys(key.split("/", 1)[0] for key in chunk_ranking))


def edit_characters(original, edited):
    if original == edited:
        return 0
    alignment = SequenceMatcher(None, original, edited, autojunk=False)
    return sum(
        (b - a) + (d - c)
        for tag, a, b, c, d in alignment.get_opcodes()
        if tag != "equal"
    )


def human_rubric(review):
    """Only validated independent references may populate semantic endpoints."""
    unavailable = {
        "reviewed_entity_accuracy": None,
        "reviewed_complete_answer": None,
        "reviewed_factual_error_rate": None,
        "reviewed_qualifier_omission_rate": None,
    }
    if review is None:
        return unavailable
    if review.get("provenance") != "INDEPENDENT_ADJUDICATION":
        raise ValueError("semantic review requires independent adjudication")

    def measured(metric):
        fields = review.get(metric, [])
        if not isinstance(fields, list) or any(
            type(value) is not bool for value in fields
        ):
            raise ValueError("reviewed items must be boolean adjudication lists")
        return ratio(sum(fields), len(fields))

    required = measured("required_supported")
    return {
        "reviewed_entity_accuracy": measured("entity_correct"),
        "reviewed_complete_answer": (required == 1) if required is not None else None,
        "reviewed_factual_error_rate": measured("factual_errors"),
        "reviewed_qualifier_omission_rate": measured("qualifier_omissions"),
    }


def measure(row, *, body_original, body_effective, review=None):
    context = row["context"]
    score = row.get("grade", {})
    ranking = row.get("ranking", {}).get("rrf_lexical_coverage")
    metrics = (
        ranking_summary(document_rankings(ranking), {"0": 1})
        if ranking is not None
        else {}
    )
    targets = [item for item in context if item["role"] == "target"]
    anchors = set(row["spans"])
    target_anchors = {a for a in anchors if any(a in item["text"] for item in targets)}
    peer_anchors = {
        a
        for a in anchors
        if any(a in item["text"] for item in context if item["role"] == "peer")
    }
    count = score.get("n_citations", 0)
    citations = score.get("citations", [])
    positions = [c["ordinal"] for c in citations if c["target"]]
    effective = [c for c in citations if c["target"] and c["fact_match"]]
    valid = score.get("parse_ok") is True
    action = edit_characters(body_original, body_effective)
    metrics.update(
        {
            "target_in_context": bool(targets),
            "target_anchor_coverage": ratio(len(target_anchors), len(anchors)),
            "local_target_citation": bool(positions) if valid else None,
            "first_target_citation": min(positions, default=None),
            "citation_source_coverage": ratio(
                len({c["source"] for c in citations if c["literal"]}),
                len({c["source"] for c in citations}),
            )
            if valid
            else None,
            "position_weighted_target_contribution": ratio(
                sum(1 / c["ordinal"] for c in effective),
                sum(1 / ordinal for ordinal in range(1, count + 1)),
            )
            if valid
            else None,
            "answer_anchor_fraction": ratio(
                score.get("answer_anchor_matches", 0), len(anchors)
            )
            if valid
            else None,
            "target_only_answer_anchor_fraction": ratio(
                score.get("target_only_anchor_matches", 0),
                len(target_anchors - peer_anchors),
            )
            if valid
            else None,
            "target_competition_citation_share": ratio(len(positions), count)
            if valid
            else None,
            "effective_target_literal": bool(effective) if valid else None,
            "effective_target_only_literal": any(c["target_only"] for c in effective)
            if valid
            else None,
            "literal_quote_integrity": ratio(
                sum(c["literal"] for c in citations), count
            )
            if valid
            else None,
            "answer_aligned_literal_support": ratio(
                sum(c["fact_match"] for c in citations), count
            )
            if valid
            else None,
            "edit_characters": action,
        }
    )
    return metrics | human_rubric(review)


def deltas_by_family(paired_metrics):
    observations = Counter()
    for control, candidate in paired_metrics:
        if control is None or candidate is None:
            observations["missing"] += 1
        elif candidate > control:
            observations["improved"] += 1
        elif candidate < control:
            observations["regressed"] += 1
        else:
            observations["tied"] += 1
    return dict(observations)
