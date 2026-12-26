"""Isolated R1 objective and independent paired gain.

Missing measurements retain an explicit null at both stages. Final gold evidence
is owned by the experiment scorer and is never an input to the planning proxy.
"""

import re
from collections import Counter
from dataclasses import dataclass
from math import isfinite
from statistics import mean

from geo.verification.evidence_alignment import lexical_form, propositions

VERSION = "r1-multiobjective-research-v1"
RESEARCH_WEIGHTS = {
    "fidelity": 0.12,
    "condition_retention": 0.12,
    "approved_coverage": 0.11,
    "query_match": 0.12,
    "extractability": 0.13,
    "budget_evidence": 0.17,
    "rank_quality": 0.10,
    "self_contained": 0.08,
    "duplicate_ratio": -0.03,
    "unsupported_expansion": -0.02,
}
PRONOUN = re.compile(r"^(?:其|它|该|上述|前述|这项|这种)")
GUARD = re.compile(r"仅|至多|至少|不得|不包含|禁止|如果|否则|适用|例外|须")
GEO_TERMS = re.compile(r"[\u3400-\u9fff]{2,}|[A-Za-z0-9]{2,}")


@dataclass(frozen=True)
class Observation:
    status: str
    content_hash: str
    metrics: dict[str, float | None]
    edit_ratio: float = 0
    model_ink_points: float | None = None
    attempted_rounds: int = 0

    def __post_init__(self):
        if (
            set(self.metrics) != set(RESEARCH_WEIGHTS)
            or any(
                v is not None and not (isfinite(v) and 0 <= v <= 1)
                for v in self.metrics.values()
            )
            or not isfinite(self.edit_ratio)
            or self.edit_ratio < 0
            or self.model_ink_points is not None
            and (not isfinite(self.model_ink_points) or self.model_ink_points < 0)
            or self.attempted_rounds < 0
        ):
            raise ValueError("Invalid research gain observation.")


def gains(root: Observation, candidate: Observation) -> dict:
    costs = {
        "edit_ratio": candidate.edit_ratio,
        "model_ink_points": candidate.model_ink_points,
        "attempted_rounds": candidate.attempted_rounds,
    }
    if candidate.status != "PASS":
        return {
            "status": candidate.status,
            "content_gain": None,
            "net": None,
            "costs": costs,
        }
    if root.content_hash == candidate.content_hash:
        return {
            "status": "NO_OP"
            if not candidate.attempted_rounds
            else "ORIGINAL_RESTORED",
            "content_gain": 0.0,
            "net": 0.0
            if not candidate.attempted_rounds
            else (
                -candidate.edit_ratio
                - 0.01 * candidate.attempted_rounds
                - 0.002 * candidate.model_ink_points
                if candidate.model_ink_points is not None
                else None
            ),
            "costs": costs,
        }
    observed = {key for key, value in candidate.metrics.items() if value is not None}
    available = {key for key, value in root.metrics.items() if value is not None}
    missing = sorted(set(RESEARCH_WEIGHTS) - (observed & available))
    if observed != available or not {"fidelity", "condition_retention"} <= observed:
        return {
            "status": "UNKNOWN",
            "content_gain": None,
            "net": None,
            "unknown": missing,
            "costs": costs,
        }
    diffs = {
        key: candidate.metrics[key] - root.metrics[key] for key in sorted(observed)
    }
    if diffs["fidelity"] < 0 or diffs["condition_retention"] < 0:
        return {
            "status": "BLOCKED",
            "content_gain": None,
            "net": None,
            "delta": diffs,
            "costs": costs,
        }
    content_gain = sum(RESEARCH_WEIGHTS[key] * change for key, change in diffs.items())
    useful = (
        "approved_coverage",
        "query_match",
        "extractability",
        "rank_quality",
        "self_contained",
    )
    if diffs.get("duplicate_ratio", 0) > 0 and not any(
        diffs.get(key, 0) > 0 for key in useful
    ):
        content_gain = min(0.0, content_gain)
    net = (
        content_gain
        - 0.25 * candidate.edit_ratio
        - 0.002 * candidate.model_ink_points
        - 0.01 * candidate.attempted_rounds
        if candidate.model_ink_points is not None
        else None
    )
    return {
        "status": "SCORED" if net is not None else "COST_UNKNOWN",
        "content_gain": content_gain,
        "net": net,
        "delta": diffs,
        "unknown": missing,
        "costs": costs,
    }


def terms(value: str) -> set[str]:
    result = set()
    for word in GEO_TERMS.findall(lexical_form(value)):
        result.update(word[i : i + 2] for i in range(len(word) - 1))
    return result


def planning_cues(source: str, current: str, query: str, approved=()) -> dict:
    """Read-time query evidence proxy with a fixed original claim denominator."""
    return planning_cues_many(source, [current], [query], approved)[0][0]


def planning_cues_many(source, currents, queries, approved=()):
    """Prepare each text and reference once for one group of local comparisons."""
    source_lines = propositions(source)
    source_keys = Counter(map(lexical_form, source_lines))
    origin = source_keys.keys()
    query_terms = [terms(query) for query in queries]
    if not origin:
        return [
            [dict.fromkeys(RESEARCH_WEIGHTS) for _ in query_terms] for _ in currents
        ]
    references = [set() for _ in query_terms]
    if any(len(q) >= 2 for q in query_terms):
        for clause in origin:
            words = terms(clause)
            for q, reference in zip(query_terms, references, strict=True):
                if len(words & q) >= 2:
                    reference.add(clause)
    guards = {clause for clause in origin if GUARD.search(clause)}
    approved_keys = set(map(lexical_form, approved))
    results = []
    for text in currents:
        if text == source:
            lines, keys = source_lines, source_keys
        else:
            lines = propositions(text)
            keys = Counter(map(lexical_form, lines))
        results.append(
            _query_cues(lines, keys, origin, references, guards, approved_keys)
        )
    return results


def _query_cues(lines, keys, origin, references, guards, approved_keys):
    # Ordered source-derived clauses that fit within a small reading window.
    readable = set()
    cursor = 0
    for line in lines:
        size = len(line)
        if cursor + size > 256:
            break
        readable.add(lexical_form(line))
        cursor += size
    retained = len(origin & keys.keys()) / len(origin)
    guarded = len(guards & keys.keys()) / len(guards) if guards else 1.0
    approved = (
        len(approved_keys & keys.keys()) / len(approved_keys) if approved_keys else None
    )
    duplicates = (len(lines) - len(keys)) / max(1, len(lines))
    unsupported = len(keys.keys() - origin - approved_keys) / max(1, len(keys))
    results = []
    for reference in references:
        relevant = reference & keys.keys()
        results.append(
            {
                "fidelity": retained,
                "condition_retention": guarded,
                "approved_coverage": approved,
                "query_match": len(relevant) / len(reference) if reference else None,
                "extractability": mean(
                    min(1.0, 115 / max(1, len(clause)))
                    * (0 if PRONOUN.search(clause) else 1)
                    for clause in relevant
                )
                if relevant
                else (0.0 if reference else None),
                "budget_evidence": len(reference & readable) / len(reference)
                if reference
                else None,
                "rank_quality": None,
                "self_contained": mean(
                    float(not PRONOUN.search(clause)) for clause in relevant
                )
                if relevant
                else (0.0 if reference else None),
                "duplicate_ratio": duplicates,
                "unsupported_expansion": unsupported,
            }
        )
    return results
