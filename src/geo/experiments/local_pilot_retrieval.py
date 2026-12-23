"""Paired exact E3 evaluation over local BGE-M3 and PostgreSQL halfvec."""

from collections.abc import Mapping
from hashlib import sha256
from time import perf_counter
from typing import Literal
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application.embedding import EmbeddingProvider, validated_vectors
from geo.application.hybrid_retrieval import RetrievalPolicy, bm25, rrf
from geo.experiments.pilot001 import ranking_summary
from geo.experiments.provenance import digest


class LocalIndex:
    def __init__(
        self,
        db: Connection,
        provider: EmbeddingProvider,
        corpus: set[str],
        *,
        storage: Literal["halfvec", "vector"] = "halfvec",
    ):
        if provider.is_mock:
            raise ValueError("E3 real vector indexing requires a real local provider.")
        if storage not in {"halfvec", "vector"}:
            raise ValueError("Unsupported vector storage.")
        self.db = db
        self.provider = provider
        self.storage = storage
        self.hashes = {
            body: sha256(body.encode()).hexdigest() for body in sorted(corpus)
        }
        embedding_start = perf_counter()
        self.vector = dict(
            zip(
                self.hashes, validated_vectors(provider, list(self.hashes)), strict=True
            )
        )
        self.embedding_seconds = perf_counter() - embedding_start
        db.exec_driver_sql(
            f"CREATE TEMP TABLE pilot_vectors (id text PRIMARY KEY, embedding {storage}(1024)) ON COMMIT DROP"
        )
        db.execute(
            text(
                f"INSERT INTO pilot_vectors VALUES (:id,CAST(:vec AS {storage}(1024)))"
            ),
            [
                {"id": key, "vec": self.vector[body]}
                for body, key in self.hashes.items()
            ],
        )
        self.snapshot = digest(
            {
                "model": provider.model_name,
                "revision": provider.provider_version,
                "dimension": provider.dimension,
                **({"storage": storage} if storage != "halfvec" else {}),
                "rows": [
                    (key, sha256(self.vector[body].encode()).hexdigest())
                    for body, key in self.hashes.items()
                ],
            }
        )

    def dense(self, query: str, docs: Mapping[str, str]) -> dict[str, float]:
        ranked = self.db.execute(
            text(f"""
            SELECT id,1-(embedding <=> CAST(:query AS {self.storage}(1024))) AS score
            FROM pilot_vectors WHERE id=ANY(CAST(:ids AS text[]))
        """),
            {
                "query": self.vector[query],
                "ids": [self.hashes[body] for body in docs.values()],
            },
        )
        scores = dict(ranked.all())
        return {key: scores[self.hashes[body]] for key, body in docs.items()}


def rank(
    query: str, docs: Mapping[str, str], index: LocalIndex | None
) -> dict[str, list[dict]]:
    settings = RetrievalPolicy()
    ids = {uuid5(NAMESPACE_URL, "pilot001/e3/" + key): key for key in docs}
    lexical = bm25(
        query, {i: docs[key] for i, key in ids.items()}, k1=settings.k1, b=settings.b
    )
    words = {ids[k]: v for k, v in lexical.items()}
    ranks = {"bm25": _order(words)}
    if index is not None:
        dense = index.dense(query, docs)
        ranks["bge_m3_pgvector"] = _order(dense)
        lookup = {key: i for i, key in ids.items()}
        combined = rrf(
            [
                [lookup[row["key"]] for row in ranks[method]]
                for method in ("bm25", "bge_m3_pgvector")
            ],
            settings.rrf_k,
        )
        ranks["rrf"] = _order({ids[k]: v for k, v in combined.items()})
    return ranks


def _order(values: Mapping[str, float]) -> list[dict]:
    return [
        {"key": name, "score": score, "rank": n}
        for n, (name, score) in enumerate(
            sorted(values.items(), key=lambda item: (-item[1], item[0])), 1
        )
    ]


def candidates(
    families: list[dict], row: dict, cell: str
) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    fellow = next(
        item
        for item in families
        if item["family"] != row["family"] and item["industry"] == row["industry"]
    )
    original = row["versions"][cell]
    fixed = {
        "C4": row["competitor_paragraphs"][0],
        "C5": row["competitor_paragraphs"][1],
        "C6": fellow["versions"]["G00"]["content"],
        "C7": "仓储例行状态：每个柜子标注编号，现场温度由值守人员登记。",
    }
    docs = {"T": original["content"], **fixed}
    chunks = {}
    ancestry = {}
    for n, (p, body) in enumerate(original["chunks"], 1):
        key = f"T-{p}-{n}"
        chunks[key] = body
        ancestry[key] = p
    chunks.update(fixed)
    return docs, chunks, ancestry


def observe(
    families: list[dict], row: dict, query: dict, cell: str, index: LocalIndex | None
) -> dict:
    docs, chunks, ancestry = candidates(families, row, cell)
    query_grades = query["gold"]
    articles = (
        {"T": max(query_grades.get(k, 0) for k in "123")}
        if any(k in query_grades for k in "123")
        else {}
    )
    if "4" in query_grades:
        articles["C4"] = query_grades["4"]
    spans = {k: query_grades[p] for k, p in ancestry.items() if p in query_grades}
    if "4" in query_grades:
        spans["C4"] = query_grades["4"]
    stages = {}
    for level, pool, gold in (
        ("article", docs, articles),
        ("paragraph", chunks, spans),
    ):
        rankings = rank(query["text"], pool, index)
        stages[level] = {
            "index_hash": digest(pool),
            "gold": gold,
            "rankings": rankings,
            "metrics": {
                name: ranking_summary([r["key"] for r in values], gold)
                for name, values in rankings.items()
            },
        }
    return {
        "family": row["family"],
        "query": query["id"],
        "arm": cell,
        "stages": stages,
        "fixed_competitor_hash": digest(
            {key: value for key, value in docs.items() if key != "T"}
        ),
        "provenance": "OFFLINE_LOCAL_REAL_EMBEDDING"
        if index is not None
        else "OFFLINE_LOCAL_BM25",
        "reranker": "NOT_RUN",
        "generation": "NOT_RUN",
        "world_evidence": False,
    }
