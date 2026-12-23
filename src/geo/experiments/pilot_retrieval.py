"""One-target replacement snapshots with real pgvector cosine scoring."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import log2
from time import perf_counter
from uuid import UUID

from sqlalchemy.engine import Connection

from geo.application.embedding import EmbeddingProvider
from geo.application.hybrid_retrieval import TOKENIZER_VERSION, bm25, rrf
from geo.benchmark.pilot001 import identifier
from geo.document_processing.ir import parse_document
from geo.document_processing.knowledge_chunking import ChunkPolicy, slice_document
from geo.experiments.local_pilot_retrieval import LocalIndex
from geo.experiments.provenance import digest


@dataclass(frozen=True)
class Entry:
    id: UUID
    family: str
    version: UUID
    arm: str
    level: str
    body: str
    section: str = ""


def entries(families: Sequence[dict]) -> tuple[list[Entry], str]:
    result = []
    policy = ChunkPolicy()
    for row in families:
        for arm, version in row["versions"].items():
            version_id, body = UUID(version["version_id"]), version["text"]
            parse_document(
                body.encode(),
                "markdown",
                version_id=version_id,
                tenant_id=identifier("synthetic"),
                source_uri=f"https://pilot.invalid/{row['family']}",
            )
            result.append(
                Entry(version_id, row["family"], version_id, arm, "article", body)
            )
            result.extend(
                Entry(
                    identifier(f"{version_id}/chunk/{chunk.chunk_index}"),
                    row["family"],
                    version_id,
                    arm,
                    "chunk",
                    chunk.chunk_text,
                    chunk.section_title,
                )
                for chunk in slice_document(body, policy)
            )
    return result, policy.version


def ranking_metrics(ranking: Sequence[UUID], relevant: set[UUID]) -> dict:
    if not relevant:
        raise ValueError("Ranking metrics require frozen relevance judgments.")
    result = {}
    for k in (1, 3, 5):
        hits = sum(item in relevant for item in ranking[:k])
        result[f"Recall@{k}"] = hits / len(relevant)
        result[f"Hit@{k}"] = int(hits > 0)
    result["MRR"] = next(
        (1 / i for i, item in enumerate(ranking, 1) if item in relevant), 0
    )
    ideal = sum(1 / log2(i + 2) for i in range(min(5, len(relevant))))
    result["NDCG@5"] = (
        sum(1 / log2(i + 2) for i, item in enumerate(ranking[:5]) if item in relevant)
        / ideal
    )
    return result


def evaluate(
    conn: Connection,
    provider: EmbeddingProvider,
    data: dict,
) -> dict:
    if provider.is_mock:
        raise ValueError("E3 requires a real embedding space.")
    documents, policy = entries(data["families"])
    queries = data["queries"]
    lookup = {item.id: item for item in documents}
    unique_texts = {x.body for x in documents} | {q["query"] for q in queries}
    all_docs = {str(item.id): item.body for item in documents}
    clock = perf_counter()
    index = LocalIndex(conn, provider, unique_texts, storage="vector")
    result = []
    snapshots = {}
    for query in queries:
        dense_scores = index.dense(query["query"], all_docs)
        for arm in ("G00", "G10", "G01", "G11"):
            for level in ("article", "chunk"):
                eligible = {
                    item.id: item.body
                    for item in documents
                    if item.level == level
                    and item.arm == (arm if item.family == query["target"] else "G00")
                }
                relevant = {
                    item_id
                    for item_id, body in eligible.items()
                    if lookup[item_id].family == query["target"]
                    and query["evidence"] in body
                }
                snapshot = {
                    "members": [
                        [str(i), digest(body)] for i, body in sorted(eligible.items())
                    ],
                    "slice_policy": policy,
                    "tokenizer": TOKENIZER_VERSION,
                    "k1": 1.2,
                    "b": 0.75,
                    "rrf_k": 60,
                    "embedding": provider.provider_version,
                    "vector_snapshot": index.snapshot,
                }
                snapshot_hash = digest(snapshot)
                snapshots[snapshot_hash] = snapshot
                lexical = bm25(query["query"], eligible, k1=1.2, b=0.75)
                lists = {
                    "BM25": sorted(lexical, key=lambda i: (-lexical[i], i)),
                    "BGE_M3_PGVECTOR": sorted(
                        eligible, key=lambda i: (-dense_scores[str(i)], i)
                    ),
                }
                fused = rrf(list(lists.values()), 60)
                lists["RRF"] = sorted(fused, key=lambda i: (-fused[i], i))
                for method, ranking in lists.items():
                    result.append(
                        {
                            "query_id": query["query_id"],
                            "target": query["target"],
                            "arm": arm,
                            "level": level,
                            "method": method,
                            "snapshot": snapshot_hash,
                            "metrics": ranking_metrics(ranking, relevant),
                            "relevant": [str(i) for i in sorted(relevant)],
                            "ranking": [
                                {
                                    "item": str(i),
                                    "family": lookup[i].family,
                                    "version_id": str(lookup[i].version),
                                    "rank": rank,
                                    "section": lookup[i].section,
                                    "relevant": i in relevant,
                                }
                                for rank, i in enumerate(ranking, 1)
                            ],
                        }
                    )
    return {
        "results": result,
        "snapshots": snapshots,
        "embedding_seconds": index.embedding_seconds,
        "ranking_seconds": perf_counter() - clock - index.embedding_seconds,
        "embedded_texts": len(unique_texts),
        "model": provider.model_name,
        "model_version": provider.provider_version,
        "postgres": conn.exec_driver_sql("SHOW server_version").scalar_one(),
        "pgvector": conn.exec_driver_sql(
            "SELECT extversion FROM pg_extension WHERE extname='vector'"
        ).scalar_one(),
        "reranker": "NOT_RUN",
        "generation": "NOT_RUN",
    }
