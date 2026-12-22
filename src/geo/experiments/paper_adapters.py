"""Synthetic fixed-source and stage-trace adapters inspired by reviewed research."""

import math
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from random import Random
from statistics import mean
from uuid import UUID

from geo.application.hybrid_retrieval import bm25, rrf

CITATION = re.compile(r"【来源\s*(\d+)】|\[(\d+)\]")
SENTENCE = re.compile(r"[^。！？；!?;\n]+[。！？；!?;]?")
METRIC_NAMESPACE = "cngeo_reference_v1"


@dataclass(frozen=True)
class Source:
    family_id: UUID
    version_id: UUID
    text: str


def _references(text: str) -> list[int]:
    return [int(match[1] or match[2]) for match in CITATION.finditer(text)]


def citation_metrics(response: str, count: int) -> dict:
    refs = _references(response)
    valid = [x for x in refs if 1 <= x <= count]
    order = list(dict.fromkeys(valid))
    counts = Counter(valid)
    parts = SENTENCE.findall(response)
    totals = [len(re.sub(r"\s+", "", CITATION.sub("", part))) for part in parts]
    weights = [math.exp(-i / max(1, len(parts))) for i in range(len(parts))]
    source_chars, weighted_chars = Counter(), Counter()
    for part, chars, weight in zip(parts, totals, weights, strict=True):
        cited = {x for x in _references(part) if 1 <= x <= count}
        for ref in cited:
            source_chars[ref] += chars / len(cited)
            weighted_chars[ref] += chars * weight / len(cited)
    return {
        "namespace": METRIC_NAMESPACE,
        "invalid_source_indices": [x for x in refs if not 1 <= x <= count],
        "citation_order": order,
        "by_position": {
            pos: {
                "count": counts[pos],
                "first_citation_order": order.index(pos) + 1 if pos in order else None,
                "citation_share": counts[pos] / len(valid) if valid else 0.0,
                "character_share": source_chars[pos] / sum(totals)
                if sum(totals)
                else 0.0,
                "position_weighted_visibility": weighted_chars[pos]
                / sum(x * w for x, w in zip(totals, weights, strict=True))
                if any(totals)
                else 0.0,
            }
            for pos in range(1, count + 1)
        },
    }


MockAnswer = Callable[[str, tuple[Source, ...], int], str]


def fixed_sources(
    query: str,
    sources: tuple[Source, ...],
    replacement: Source,
    simulator: MockAnswer,
    *,
    expected_count: int = 5,
    repeats: int = 5,
    seed: int,
    order: str = "balanced",
) -> list[dict]:
    families = {source.family_id for source in sources}
    if (
        len(sources) != expected_count
        or not 2 <= expected_count <= 50
        or len(families) != len(sources)
        or replacement.family_id not in families
        or not 1 <= repeats <= 1000
        or order not in {"balanced", "random"}
    ):
        raise ValueError("Invalid fixed-source design.")
    original = next(s for s in sources if s.family_id == replacement.family_id)
    if original.version_id == replacement.version_id:
        raise ValueError("Replacement must have its own immutable version.")
    rng = Random(f"{seed}:{query}")
    base = list(sources)
    rng.shuffle(base)
    records = []
    for i in range(repeats):
        offset = i % len(base)
        items = (
            base[offset:] + base[:offset]
            if order == "balanced"
            else rng.sample(base, len(base))
        )
        position = next(
            j for j, s in enumerate(items) if s.family_id == replacement.family_id
        )
        variants = (
            ("original", tuple(items)),
            (
                "optimized",
                tuple(items[:position] + [replacement] + items[position + 1 :]),
            ),
        )
        for arm, candidates in variants:
            output = simulator(query, candidates, i)
            records.append(
                {
                    "source": "MOCK",
                    "query": query,
                    "repeat": i,
                    "arm": arm,
                    "allocation": order,
                    "seed": seed,
                    "ordered_sources": [str(s.version_id) for s in candidates],
                    "target_position": position + 1,
                    "raw_answer": output,
                    "metrics": citation_metrics(output, len(candidates)),
                }
            )
    return records


def paired_visibility(records: list[dict]) -> dict:
    pairs: dict[int, dict] = {}
    for row in records:
        sides = pairs.setdefault(row["repeat"], {})
        if row["arm"] in sides or row["metrics"]["namespace"] != METRIC_NAMESPACE:
            raise ValueError("Duplicate or incompatible E2 record.")
        sides[row["arm"]] = row
    points = []
    for sides in pairs.values():
        left, right = sides["original"], sides["optimized"]
        position = left["target_position"]
        if (
            left["query"] != right["query"]
            or position != right["target_position"]
            or any(
                a != b
                for i, (a, b) in enumerate(
                    zip(left["ordered_sources"], right["ordered_sources"], strict=True),
                    1,
                )
                if i != position
            )
        ):
            raise ValueError("Mixed or unpaired candidate order.")
        points.append(
            right["metrics"]["by_position"][position]["position_weighted_visibility"]
            - left["metrics"]["by_position"][position]["position_weighted_visibility"]
        )
    return {
        "namespace": METRIC_NAMESPACE,
        "within_query_repeat_pairs": len(points),
        "mean_delta": mean(points),
        "source": "MOCK",
    }


def staged_retrieval(
    query: str,
    documents: tuple[Source, ...],
    mock_generator: MockAnswer,
    *,
    top_k: int,
    mock_reranker: Callable | None = None,
    dense_scores: dict[UUID, float] | None = None,
) -> dict:
    by_id = {row.version_id: row for row in documents}
    if (
        not documents
        or len(by_id) != len(documents)
        or len({s.family_id for s in documents}) != len(documents)
        or top_k < 1
    ):
        raise ValueError("E3 corpus must contain one version per family.")
    scores = bm25(query, {i: row.text for i, row in by_id.items()}, k1=1.2, b=0.75)
    retrieved = sorted(scores, key=lambda i: (-scores[i], i))
    dense = []
    if dense_scores is not None:
        if set(dense_scores) != by_id.keys() or not all(
            map(math.isfinite, dense_scores.values())
        ):
            raise ValueError(
                "Dense scores must be finite for the same E3 source versions."
            )
        dense = sorted(dense_scores, key=lambda i: (-dense_scores[i], i))
    fused = rrf([retrieved, dense], 60)
    fused_order = sorted(fused, key=lambda i: (-fused[i], i))
    context = fused_order[:top_k]
    ranked = (
        list(mock_reranker(query, tuple(context))) if mock_reranker else context.copy()
    )
    if len(ranked) != len(context) or set(ranked) != set(context):
        raise ValueError("Mock reranker cannot add or remove candidates.")
    answer = mock_generator(query, tuple(by_id[i] for i in ranked), 0)
    metrics = citation_metrics(answer, len(ranked))
    cited = {ranked[i - 1] for i in metrics["citation_order"]}
    return {
        "query": query,
        "retrieval": "WP06_BM25_CPU",
        "fusion": "WP06_RRF_BM25_AND_DENSE"
        if dense
        else "WP06_RRF_SINGLE_LEXICAL_LIST",
        "vectors": "EXTERNAL_DENSE_INPUT" if dense else "NOT_RUN",
        "reranking": "MOCK" if mock_reranker else "NOT_RUN",
        "generation": "MOCK",
        "raw_answer": answer,
        "invalid_citations": metrics["invalid_source_indices"],
        "candidates": [
            {
                "family_id": str(doc.family_id),
                "version_id": str(doc.version_id),
                "retrieval_rank": retrieved.index(doc.version_id) + 1
                if doc.version_id in retrieved
                else None,
                **(
                    {
                        "dense_rank": dense.index(doc.version_id) + 1,
                        "hybrid_rank": fused_order.index(doc.version_id) + 1,
                    }
                    if dense
                    else {}
                ),
                "rerank_rank": ranked.index(doc.version_id) + 1
                if mock_reranker and doc.version_id in ranked
                else None,
                "entered_context": doc.version_id in ranked,
                "context_position": ranked.index(doc.version_id) + 1
                if doc.version_id in ranked
                else None,
                "cited": doc.version_id in cited,
            }
            for doc in documents
        ],
    }


def stages_before_after(
    query, documents, replacement, generator, *, top_k, mock_reranker=None
):
    prior = staged_retrieval(
        query, documents, generator, top_k=top_k, mock_reranker=mock_reranker
    )
    revised = tuple(
        replacement if item.family_id == replacement.family_id else item
        for item in documents
    )
    if revised == documents:
        raise ValueError("Replacement does not match the E3 corpus.")
    after = staged_retrieval(
        query, revised, generator, top_k=top_k, mock_reranker=mock_reranker
    )
    identity = str(replacement.family_id)
    return {
        "original": prior,
        "optimized": after,
        "target": identity,
        "stage_comparison": [
            next(row for row in stage["candidates"] if row["family_id"] == identity)
            for stage in (prior, after)
        ],
    }
