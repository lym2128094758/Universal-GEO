"""Point-in-time adapters for query/model evidence and frozen direction signs."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from math import ceil, isfinite

from geo.features.manifest import manifest


def visible_at(available_at: datetime, decided_at: datetime) -> bool:
    return (
        available_at.utcoffset() is not None
        and decided_at.utcoffset() is not None
        and available_at <= decided_at
    )


def dynamic_evidence(
    values: Mapping[str, float], available_at: datetime, decided_at: datetime
) -> dict[str, float]:
    """Accept raw failure rate or the canonical value, never transform twice."""
    if not visible_at(available_at, decided_at):
        raise ValueError("Evidence is unavailable at the decision time.")
    columns = manifest()["features"][-1]["components"]
    terms = dict(values)
    if "fail_rate_30d" in terms:
        raw = terms.pop("fail_rate_30d")
        if "neg_fail_rate_30d" in terms or not 0 <= raw <= 1:
            raise ValueError("Failure direction is ambiguous or invalid.")
        terms["neg_fail_rate_30d"] = -raw
    if (
        terms.keys() != set(columns)
        or not all(map(isfinite, terms.values()))
        or not -1 <= terms["neg_fail_rate_30d"] <= 0
        or terms["ci_width"] < 0
    ):
        raise ValueError("Invalid evidence components.")
    return {key: terms[key] for key in columns}


def fanout_tail(scores: Sequence[float], *, model: str, is_mock: bool) -> float:
    if (
        model != "bge-reranker-v2-m3"
        or is_mock
        or not scores
        or not all(0 <= value <= 1 for value in scores)
    ):
        raise ValueError(
            "A real frozen model and normalized Fan-Out scores are required."
        )
    tail = sorted(scores)[: ceil(len(scores) / 5)]
    return sum(tail) / len(tail)


def title_rrf(
    candidate_id: str,
    bm25_rank: Sequence[str],
    vector_rank: Sequence[str],
    *,
    query_id: str,
    query_version: str,
    tokenizer_version: str,
    embedding_space_id: str,
    model_version: str,
    k: int,
    is_mock: bool,
) -> dict:
    candidates = set(bm25_rank)
    if (
        is_mock
        or not query_id
        or not query_version
        or not tokenizer_version
        or not embedding_space_id
        or not model_version
        or k < 1
        or not candidates
        or set(vector_rank) != candidates
        or len(bm25_rank) != len(candidates)
        or len(vector_rank) != len(candidates)
        or candidate_id not in candidates
    ):
        raise ValueError(
            "RRF requires explicit matched candidate rankings and real model provenance."
        )
    ranks = [bm25_rank.index(candidate_id) + 1, vector_rank.index(candidate_id) + 1]
    return {
        "score": sum(1 / (k + rank) for rank in ranks) / (2 / (k + 1)),
        "ranks": ranks,
        "candidates": sorted(candidates),
        "query_id": query_id,
        "query_version": query_version,
        "tokenizer_version": tokenizer_version,
        "embedding_space_id": embedding_space_id,
        "model_version": model_version,
        "rrf_k": k,
    }
