"""Authorized BM25 and pgvector retrieval over the existing WP06 chunk catalogue."""

import re
from collections import Counter
from dataclasses import dataclass
from math import log1p
from typing import Literal
from uuid import UUID

from sqlalchemy import text

from geo.application.content_errors import ContentError, invalid
from geo.application.embedding import validated_vectors
from geo.application.knowledge import KnowledgeService

TOKENIZER_VERSION = "wp06b-cjk-dictionary-v1"
DICTIONARY = frozenset(
    ("考研", "课程", "线上", "直播", "课时", "政策", "分数线", "复试", "价格")
)
PARTS = re.compile(r"[\u3400-\u9fff]+|[a-z0-9]+(?:[-_./][a-z0-9]+)*", re.IGNORECASE)


def tokenize(text_: str) -> list[str]:
    tokens = []
    for match in PARTS.finditer(text_.casefold()):
        value = match.group()
        if "\u3400" <= value[0] <= "\u9fff":
            for index, char in enumerate(value):
                tokens.append(char)
                pair = value[index : index + 2]
                if len(pair) == 2:
                    tokens.append(pair)
                for width in (3, 4):
                    word = value[index : index + width]
                    if len(word) == width and word in DICTIONARY:
                        tokens.append(word)
        else:
            tokens.append(value)
    return tokens


@dataclass(frozen=True)
class RetrievalPolicy:
    k1: float = 1.2
    b: float = 0.75
    rrf_k: int = 60
    max_candidates: int = 5000

    def __post_init__(self) -> None:
        if not (
            0 < self.k1 <= 10
            and 0 <= self.b <= 1
            and self.rrf_k >= 1
            and 1 <= self.max_candidates <= 10_000
        ):
            raise ValueError("Invalid retrieval policy.")


def bm25(
    query: str, documents: dict[UUID, str], *, k1: float, b: float
) -> dict[UUID, float]:
    bags = {
        identifier: Counter(tokenize(body)) for identifier, body in documents.items()
    }
    lengths = {identifier: sum(bag.values()) for identifier, bag in bags.items()}
    if not lengths or not sum(lengths.values()):
        return {}
    avg = sum(lengths.values()) / len(lengths)
    terms = set(tokenize(query))
    idfs = {}
    for term in sorted(terms):
        occurrences = sum(term in bag for bag in bags.values())
        idfs[term] = log1p((len(bags) - occurrences + 0.5) / (occurrences + 0.5))
    scores = {}
    for identifier, bag in bags.items():
        factor = k1 * (1 - b + b * lengths[identifier] / avg)
        value = sum(
            weight * bag[term] * (k1 + 1) / (bag[term] + factor)
            for term, weight in idfs.items()
            if term in bag
        )
        if value > 0:
            scores[identifier] = value
    return scores


def rrf(rankings: list[list[UUID]], k: int) -> dict[UUID, float]:
    scores: dict[UUID, float] = {}
    for ranking in rankings:
        for rank, identifier in enumerate(dict.fromkeys(ranking), start=1):
            scores[identifier] = scores.get(identifier, 0) + 1 / (k + rank)
    return scores


ELIGIBLE = """
SELECT c.knowledge_chunk_id,c.chunk_text,c.chunk_index,c.chunk_sha256,d.source_article_id,d.knowledge_base_id,
    v.article_version_id, v.content_sha256,r.root_family_id,r.raw_object_uri AS source_uri,m.corpus_zone,
    evidence.fact_ids,evidence.fact_evidence
FROM geo_core.knowledge_chunks c
JOIN geo_core.knowledge_document_versions v USING (tenant_id,knowledge_version_id)
JOIN geo_core.knowledge_documents d USING (tenant_id,document_id)
JOIN geo_core.active_materials m ON m.tenant_id=d.tenant_id AND m.project_id=d.project_id
    AND m.article_version_id=v.article_version_id AND m.corpus_zone=:zone
JOIN geo_core.retained_article_objects r ON r.article_version_id=v.article_version_id AND r.object_kind='raw'
LEFT JOIN LATERAL (
    SELECT array_agg(f.claim_id ORDER BY f.claim_id) AS fact_ids,
      jsonb_agg(jsonb_build_object('claim_id',f.claim_id,'text',fc.payload->>'evidence_text',
        'start',fc.payload->'evidence_start') ORDER BY f.claim_id) AS fact_evidence
    FROM geo_core.factual_claims f JOIN geo_core.fact_candidates fc ON fc.candidate_id=f.candidate_id
    WHERE f.tenant_id=m.tenant_id AND f.source_material_id=m.material_id AND f.claim_status='ACTIVE'
      AND f.valid_period @> statement_timestamp() AND f.sys_period @> statement_timestamp()
      AND strpos(c.chunk_text,fc.payload->>'evidence_text')>0
) evidence ON :zone='fact'
WHERE d.tenant_id=:tenant AND d.project_id=:project AND d.knowledge_base_id=:base
  AND m.corpus_zone IN ('fact','case','external')
  AND (:zone <> 'fact' OR evidence.fact_ids IS NOT NULL)
  AND NOT EXISTS (SELECT 1 FROM geo_core.restricted_material_versions rv WHERE rv.version_id=v.article_version_id)
"""


def _rank(scores: dict[UUID, float]) -> list[UUID]:
    return sorted(scores, key=lambda identifier: (-scores[identifier], identifier))


def retrieve(
    service: KnowledgeService,
    project_id: UUID,
    base_id: UUID,
    query: str,
    *,
    mode: Literal["keyword_only", "vector_only", "hybrid"] = "keyword_only",
    corpus_zone: Literal["fact", "case", "external"] = "fact",
    evaluation: bool = False,
    limit: int = 20,
    policy: RetrievalPolicy | None = None,
) -> dict:
    service._repo(project_id, base_id)
    if (
        corpus_zone not in {"fact", "case", "external"}
        or mode not in {"keyword_only", "vector_only", "hybrid"}
        or not query.strip()
        or len(query) > 4096
        or not 1 <= limit <= 100
    ):
        raise invalid("Invalid retrieval scope or parameters.")
    if mode != "keyword_only" and service.provider.is_mock and not evaluation:
        raise ContentError(
            409, "ERR_GATE_BLOCKED", "Mock vectors are limited to evaluation."
        )
    settings = policy if policy is not None else RetrievalPolicy()
    params = {
        "tenant": service.tenant_id,
        "project": project_id,
        "base": base_id,
        "zone": corpus_zone,
    }
    rows = service.db.execute(
        text(ELIGIBLE + " ORDER BY c.knowledge_chunk_id LIMIT :cap"),
        params | {"cap": settings.max_candidates + 1},
    ).mappings()
    candidates = {row["knowledge_chunk_id"]: dict(row) for row in rows}
    if len(candidates) > settings.max_candidates:
        raise ContentError(
            409, "ERR_GATE_BLOCKED", "Authorized corpus exceeds the local BM25 limit."
        )
    lexical = (
        bm25(
            query,
            {identifier: row["chunk_text"] for identifier, row in candidates.items()},
            k1=settings.k1,
            b=settings.b,
        )
        if mode != "vector_only"
        else {}
    )
    semantic: dict[UUID, float] = {}
    if mode != "keyword_only" and candidates:
        provider = service.provider
        vector = validated_vectors(provider, [query])[0]
        result = service.db.execute(
            text(f"""
            WITH eligible AS ({ELIGIBLE})
            SELECT e.knowledge_chunk_id, 1 - (e.embedding <=> CAST(:vector AS halfvec(1024))) AS similarity
            FROM geo_core.knowledge_chunk_embeddings e JOIN eligible c USING (knowledge_chunk_id)
            WHERE e.tenant_id=:tenant AND e.embedding_model=:model AND e.provider_version=:version
              AND e.embedding_dimension=:dimension AND e.is_mock=:mock
              AND e.knowledge_chunk_id=ANY(CAST(:ids AS uuid[]))
        """),
            params
            | {
                "vector": vector,
                "model": provider.model_name,
                "version": provider.provider_version,
                "dimension": provider.dimension,
                "mock": provider.is_mock,
                "ids": list(candidates),
            },
        )
        semantic = dict(result.all())
    keyword_rank, vector_rank = _rank(lexical), _rank(semantic)
    combined = (
        rrf([keyword_rank, vector_rank], settings.rrf_k)
        if mode == "hybrid"
        else (lexical or semantic)
    )

    def hits(ranking: list[UUID], scores: dict[UUID, float]) -> list[dict]:
        return [
            candidates[identifier] | {"rank": rank, "score": scores[identifier]}
            for rank, identifier in enumerate(ranking[:limit], start=1)
        ]

    return {
        "mode": mode,
        "mock_vectors": mode != "keyword_only" and service.provider.is_mock,
        "tokenizer_version": TOKENIZER_VERSION,
        "k1": settings.k1,
        "b": settings.b,
        "rrf_k": settings.rrf_k,
        "keyword": hits(keyword_rank, lexical),
        "vector": hits(vector_rank, semantic),
        "results": hits(_rank(combined), combined),
    }
