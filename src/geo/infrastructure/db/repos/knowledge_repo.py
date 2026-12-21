"""Tenant-scoped PostgreSQL queries for the WP06 knowledge catalogue."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application.content_errors import forbidden
from geo.application.embedding import EmbeddingProvider
from geo.document_processing.knowledge_chunking import Chunk
from geo.document_processing.retention import P0Record


class KnowledgeRepo:
    def __init__(
        self, connection: Connection, tenant_id: UUID, project_id: UUID, base_id: UUID
    ) -> None:
        self.db = connection
        self.scope = {"tenant": tenant_id, "project": project_id, "base": base_id}
        if not self.db.scalar(
            text("""
            SELECT EXISTS (SELECT 1 FROM geo_core.knowledge_bases
            WHERE tenant_id=:tenant AND project_id=:project AND knowledge_base_id=:base)
        """),
            self.scope,
        ):
            raise forbidden()

    def start_job(self, source_ref: str | None) -> UUID:
        return self.db.execute(
            text("""
            INSERT INTO geo_core.knowledge_ingestion_jobs (tenant_id,project_id,knowledge_base_id,source_ref)
            VALUES (:tenant,:project,:base,:source_ref) RETURNING job_id
        """),
            self.scope | {"source_ref": source_ref},
        ).scalar_one()

    def finish_job(
        self,
        job_id: UUID,
        status: str,
        version: UUID | None,
        stage: str | None = None,
        code: str | None = None,
    ) -> dict:
        row = (
            self.db.execute(
                text("""
            UPDATE geo_core.knowledge_ingestion_jobs
            SET status=:status, knowledge_version_id=:version, failure_stage=:stage,
                error_code=:code, finished_at=clock_timestamp()
            WHERE job_id=:id AND tenant_id=:tenant AND project_id=:project AND knowledge_base_id=:base
            RETURNING *
        """),
                self.scope
                | {
                    "id": job_id,
                    "status": status,
                    "version": version,
                    "stage": stage,
                    "code": code,
                },
            )
            .mappings()
            .one()
        )
        return dict(row)

    def get_ingestion_job(self, job_id: UUID) -> dict:
        row = (
            self.db.execute(
                text("""
            SELECT * FROM geo_core.knowledge_ingestion_jobs
            WHERE job_id=:id AND tenant_id=:tenant AND project_id=:project AND knowledge_base_id=:base
        """),
                self.scope | {"id": job_id},
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise forbidden()
        return dict(row)

    def version_for_uri(self, source_uri: str) -> UUID:
        version_id = self.db.scalar(
            text("""
            SELECT r.article_version_id FROM geo_core.retained_article_objects r
            JOIN geo_core.source_articles a USING (tenant_id,source_article_id)
            WHERE a.portfolio_id=:project AND r.tenant_id=:tenant
              AND r.raw_object_uri=:uri AND r.object_kind='raw'
        """),
            self.scope | {"uri": source_uri},
        )
        if version_id is None:
            raise forbidden()
        return version_id

    def lock_version(self, version_id: UUID) -> UUID | None:
        self.db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"),
            {"key": f"geo.wp06:{self.scope['base']}:{version_id}"},
        )
        return self.db.scalar(
            text("""
            SELECT v.knowledge_version_id FROM geo_core.knowledge_document_versions v
            JOIN geo_core.knowledge_documents d USING (tenant_id,document_id)
            WHERE d.tenant_id=:tenant AND d.project_id=:project AND d.knowledge_base_id=:base
              AND v.article_version_id=:version
        """),
            self.scope | {"version": version_id},
        )

    def insert_version(self, record: P0Record, chunking_version: str) -> UUID:
        params = self.scope | {"source": record.source_article_id}
        self.db.execute(
            text("""
            INSERT INTO geo_core.knowledge_documents(tenant_id,project_id,knowledge_base_id,source_article_id)
            VALUES (:tenant,:project,:base,:source) ON CONFLICT (knowledge_base_id,source_article_id) DO NOTHING
        """),
            params,
        )
        return self.db.execute(
            text("""
            INSERT INTO geo_core.knowledge_document_versions
                (tenant_id,document_id,source_article_id,article_version_id,content_sha256,chunking_version)
            SELECT tenant_id,document_id,source_article_id,:version,:digest,:policy
            FROM geo_core.knowledge_documents WHERE tenant_id=:tenant AND project_id=:project
              AND knowledge_base_id=:base AND source_article_id=:source
            RETURNING knowledge_version_id
        """),
            params
            | {
                "version": record.article_version_id,
                "digest": record.content_sha256,
                "policy": chunking_version,
            },
        ).scalar_one()

    def insert_chunks(
        self,
        version_id: UUID,
        chunks: list[Chunk],
        vectors: list[str],
        provider: EmbeddingProvider,
    ) -> None:
        for chunk, vector in zip(chunks, vectors, strict=True):
            chunk_id = self.db.execute(
                text("""
                INSERT INTO geo_core.knowledge_chunks(tenant_id,knowledge_version_id,chunk_index,section_title,
                    heading_breadcrumb,chunk_text,chunk_sha256,token_count)
                VALUES (:tenant,:version,:index,:section,:breadcrumb,:body,:sha,:tokens)
                RETURNING knowledge_chunk_id
            """),
                {
                    "tenant": self.scope["tenant"],
                    "version": version_id,
                    "index": chunk.chunk_index,
                    "section": chunk.section_title,
                    "breadcrumb": chunk.heading_breadcrumb,
                    "body": chunk.chunk_text,
                    "sha": chunk.chunk_sha256,
                    "tokens": chunk.token_count,
                },
            ).scalar_one()
            self.db.execute(
                text("""
                INSERT INTO geo_core.knowledge_chunk_embeddings(tenant_id,knowledge_chunk_id,embedding_model,
                    provider_version,embedding_dimension,is_mock,embedding)
                VALUES (:tenant,:chunk,:model,:provider_version,:dimension,:mock,CAST(:vector AS halfvec(1024)))
            """),
                {
                    "tenant": self.scope["tenant"],
                    "chunk": chunk_id,
                    "model": provider.model_name,
                    "provider_version": provider.provider_version,
                    "dimension": provider.dimension,
                    "mock": provider.is_mock,
                    "vector": vector,
                },
            )

    def list_documents(self, limit: int, offset: int) -> list[dict]:
        rows = self.db.execute(
            text("""
            SELECT d.*, a.root_family_id, a.title FROM geo_core.knowledge_documents d
            JOIN geo_core.source_articles a USING (tenant_id,source_article_id)
            WHERE d.tenant_id=:tenant AND d.project_id=:project AND d.knowledge_base_id=:base
              AND EXISTS(SELECT 1 FROM geo_core.knowledge_document_versions v WHERE v.document_id=d.document_id
                  AND NOT EXISTS(SELECT 1 FROM geo_core.restricted_material_versions rv WHERE rv.version_id=v.article_version_id))
            ORDER BY d.created_at,d.document_id LIMIT :limit OFFSET :offset
        """),
            self.scope | {"limit": limit, "offset": offset},
        ).mappings()
        return [dict(row) for row in rows]

    def get_document(self, document_id: UUID) -> dict:
        params = self.scope | {"doc": document_id}
        doc = (
            self.db.execute(
                text("""
            SELECT d.*, a.root_family_id, a.title FROM geo_core.knowledge_documents d
            JOIN geo_core.source_articles a USING (tenant_id,source_article_id)
            WHERE d.tenant_id=:tenant AND d.project_id=:project AND d.knowledge_base_id=:base AND d.document_id=:doc
        """),
                params,
            )
            .mappings()
            .one_or_none()
        )
        if doc is None:
            raise forbidden()
        versions = self.db.execute(
            text("""
            SELECT v.*, r.raw_object_uri AS source_uri, r.version_num, av.parent_version_id
            FROM geo_core.knowledge_document_versions v
            JOIN geo_core.retained_article_objects r ON r.article_version_id=v.article_version_id AND r.object_kind='raw'
            JOIN geo_core.article_versions av ON av.version_id=v.article_version_id
            WHERE v.tenant_id=:tenant AND v.document_id=:doc
              AND NOT EXISTS(SELECT 1 FROM geo_core.restricted_material_versions rv WHERE rv.version_id=v.article_version_id)
            ORDER BY r.version_num
        """),
            params,
        ).mappings()
        visible = [dict(row) for row in versions]
        if not visible:
            raise forbidden()
        return dict(doc) | {"versions": visible}

    def select_chunks(
        self,
        provider: EmbeddingProvider,
        *,
        vector: str | None = None,
        keyword: str | None = None,
        source_article_id: UUID | None = None,
        document_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict]:
        rows = self.db.execute(
            text("""
            SELECT c.*, d.knowledge_base_id, d.project_id, d.document_id, d.source_article_id, v.article_version_id,
                v.content_sha256, r.root_family_id, r.raw_object_uri AS source_uri, v.chunking_version,
                e.embedding_model, e.provider_version, e.embedding_dimension, e.is_mock,
                CASE WHEN CAST(:vector AS halfvec(1024)) IS NULL THEN NULL
                     ELSE 1 - (e.embedding <=> CAST(:vector AS halfvec(1024))) END AS similarity
            FROM geo_core.knowledge_chunks c
            JOIN geo_core.knowledge_document_versions v USING (tenant_id,knowledge_version_id)
            JOIN geo_core.knowledge_documents d USING (tenant_id,document_id)
            JOIN geo_core.retained_article_objects r ON r.article_version_id=v.article_version_id AND r.object_kind='raw'
            JOIN geo_core.knowledge_chunk_embeddings e
              ON e.tenant_id=c.tenant_id AND e.knowledge_chunk_id=c.knowledge_chunk_id
            WHERE d.tenant_id=:tenant AND d.project_id=:project AND d.knowledge_base_id=:base
              AND NOT EXISTS(SELECT 1 FROM geo_core.restricted_material_versions rv WHERE rv.version_id=v.article_version_id)
              AND NOT EXISTS(SELECT 1 FROM geo_core.client_materials m
                  WHERE m.tenant_id=v.tenant_id AND m.article_version_id=v.article_version_id AND m.corpus_zone='research')
              AND (CAST(:source AS uuid) IS NULL OR d.source_article_id=:source)
              AND (CAST(:doc AS uuid) IS NULL OR d.document_id=:doc)
              AND (CAST(:keyword AS text) IS NULL OR strpos(lower(c.chunk_text),lower(:keyword))>0)
              AND (CAST(:vector AS halfvec(1024)) IS NULL OR
                   (e.embedding_model=:model AND e.provider_version=:provider_version AND e.is_mock=:mock))
            ORDER BY similarity DESC NULLS LAST, v.created_at, c.chunk_index, c.knowledge_chunk_id
            LIMIT :limit OFFSET :offset
        """),
            self.scope
            | {
                "vector": vector,
                "keyword": keyword,
                "source": source_article_id,
                "doc": document_id,
                "limit": limit,
                "offset": offset,
                "model": provider.model_name,
                "provider_version": provider.provider_version,
                "mock": provider.is_mock,
            },
        ).mappings()
        return [dict(row) for row in rows]
