"""WP06 internal knowledge service. Call inside an authenticated tenant transaction."""

from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from geo.application.article_import import prepare_article
from geo.application.content_errors import ContentError, forbidden, invalid
from geo.application.content_models import ArticleImport
from geo.application.embedding import EmbeddingProvider, validated_vectors
from geo.application.knowledge_inputs import batch_files, read_file
from geo.document_processing.knowledge_chunking import ChunkPolicy, slice_document
from geo.infrastructure.db.repos.article_repo import get_version, import_article
from geo.infrastructure.db.repos.knowledge_repo import KnowledgeRepo
from geo.infrastructure.db.repos.project_repo import get_project
from geo.infrastructure.db.repos.retention_repo import (
    ancestry,
    raw_record,
    read_verified,
)
from geo.infrastructure.storage.object_store import ObjectStore, StorageError


def _page(limit: int, offset: int) -> None:
    if not 1 <= limit <= 100 or offset < 0:
        raise invalid("Invalid pagination.")


class KnowledgeService:
    def __init__(
        self,
        db: Connection,
        tenant_id: UUID,
        store: ObjectStore,
        provider: EmbeddingProvider,
        policy: ChunkPolicy | None = None,
    ) -> None:
        if not db.scalar(
            text("""
            SELECT current_user='role_prod_app'
              AND NULLIF(current_setting('geo.tenant_id',true),'')=:tenant
              AND NULLIF(current_setting('app.current_tenant_id',true),'')=:tenant
        """),
            {"tenant": str(tenant_id)},
        ):
            raise forbidden()
        self.db = db
        self.tenant_id = tenant_id
        self.store = store
        self.provider = provider
        self.policy = policy if policy is not None else ChunkPolicy()

    def create_knowledge_base(self, project_id: UUID, name: str) -> dict:
        get_project(self.db, project_id)
        name = name.strip()
        if not 1 <= len(name) <= 200 or "\x00" in name:
            raise invalid("Invalid knowledge base name.")
        params = {"tenant": self.tenant_id, "project": project_id, "name": name}
        self.db.execute(
            text("""
            INSERT INTO geo_core.knowledge_bases(tenant_id,project_id,name)
            VALUES (:tenant,:project,:name) ON CONFLICT (tenant_id,project_id,name) DO NOTHING
        """),
            params,
        )
        row = (
            self.db.execute(
                text("""
            SELECT * FROM geo_core.knowledge_bases WHERE tenant_id=:tenant AND project_id=:project AND name=:name
        """),
                params,
            )
            .mappings()
            .one()
        )
        return dict(row)

    def _repo(self, project_id: UUID, base_id: UUID) -> KnowledgeRepo:
        return KnowledgeRepo(self.db, self.tenant_id, project_id, base_id)

    def _upload(self, article: ArticleImport) -> UUID:
        result = import_article(
            self.db, self.tenant_id, prepare_article(article), self.store
        )
        if result.article.version_id is None:
            raise ContentError(
                409,
                "ERR_P0_BACKFILL_REQUIRED",
                "Source version has no retained object.",
            )
        return result.article.version_id

    def ingest_document(
        self,
        project_id: UUID,
        base_id: UUID,
        *,
        version_id: UUID | None = None,
        object_uri: str | None = None,
        article: ArticleImport | None = None,
    ) -> dict:
        if sum(value is not None for value in (version_id, object_uri, article)) != 1:
            raise invalid(
                "Choose exactly one article version, retained URI, or upload."
            )
        repo = self._repo(project_id, base_id)

        def resolve() -> UUID:
            if version_id is not None:
                return version_id
            if object_uri is not None:
                return repo.version_for_uri(object_uri)
            if article is None or article.project_id != project_id:
                raise forbidden()
            return self._upload(article)

        return self._ingest(
            repo, project_id, resolve, str(version_id) if version_id else None
        )

    def ingest_directory(
        self,
        project_id: UUID,
        base_id: UUID,
        directory: Path,
        *,
        allowed_root: Path,
    ) -> list[dict]:
        repo = self._repo(project_id, base_id)
        jobs = []
        for path in batch_files(allowed_root, directory):

            def resolve(file: Path = path) -> UUID:
                input_format, content = read_file(file)
                return self._upload(
                    ArticleImport(
                        project_id=project_id,
                        title=file.stem,
                        input_format=input_format,
                        content=content,
                    )
                )

            jobs.append(self._ingest(repo, project_id, resolve, path.name))
        return jobs

    def _ingest(
        self,
        repo: KnowledgeRepo,
        project_id: UUID,
        resolve: Callable[[], UUID],
        source_ref: str | None,
    ) -> dict:
        job_id = repo.start_job(source_ref)
        stage = "source"
        try:
            with self.db.begin_nested():
                version_id = resolve()
                source = get_version(self.db, version_id)
                if (
                    source.project_id != project_id
                    or source.tenant_id != self.tenant_id
                ):
                    raise forbidden()
                stage = "retention"
                record = raw_record(self.db, version_id)
                if record is None:
                    raise ContentError(
                        409,
                        "ERR_P0_BACKFILL_REQUIRED",
                        "Source version has no retained object.",
                    )
                chain = ancestry(self.db, version_id)
                links = self.db.execute(
                    text("""
                    SELECT src_entity_id,dst_entity_id FROM geo_core.lineage_edges
                    WHERE relation_type='VERSION_PARENT' AND dst_entity_id=ANY(CAST(:chain AS uuid[]))
                """),
                    {"chain": chain},
                ).all()
                if set(links) != set(pairwise(chain)):
                    raise StorageError("Version lineage is incomplete.")
                raw = read_verified(self.store, record).decode("utf-8")
                previous = repo.lock_version(version_id)
                if previous is not None:
                    return repo.finish_job(job_id, "succeeded", previous)

                stage = "chunking"
                normalized = prepare_article(
                    ArticleImport(
                        project_id=project_id,
                        title=source.title,
                        input_format=record.input_format,
                        content=raw,
                    ),
                    structure_tables=True,
                ).content_markdown
                normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
                chunks = slice_document(
                    normalized, self.policy, markdown=record.input_format != "text"
                )
                if not chunks:
                    raise invalid("The document contains no sliceable text.")

                stage = "embedding"
                vectors = self._embed([chunk.chunk_text for chunk in chunks])
                stage = "persistence"
                knowledge_version = repo.insert_version(record, self.policy.version)
                repo.insert_chunks(knowledge_version, chunks, vectors, self.provider)
                return repo.finish_job(job_id, "succeeded", knowledge_version)
        except ContentError as exc:
            status = (
                "backfill_required"
                if exc.code == "ERR_P0_BACKFILL_REQUIRED"
                else "failed"
            )
            return repo.finish_job(job_id, status, None, stage, exc.code)
        except StorageError:
            return repo.finish_job(job_id, "failed", None, stage, "ERR_GATE_BLOCKED")
        except (ValueError, OSError):
            return repo.finish_job(job_id, "failed", None, stage, "ERR_SCHEMA_INVALID")
        except SQLAlchemyError:
            return repo.finish_job(
                job_id, "failed", None, stage, "ERR_DATABASE_UNAVAILABLE"
            )

    def _embed(self, texts: list[str]) -> list[str]:
        try:
            return validated_vectors(self.provider, texts)
        except Exception:  # noqa: BLE001 - Third-party provider errors must become safe job outcomes.
            raise ContentError(
                503,
                "ERR_EMBEDDING_UNAVAILABLE",
                "Embedding batch failed validation or execution.",
            ) from None

    def list_documents(
        self, project_id: UUID, base_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> list[dict]:
        _page(limit, offset)
        return self._repo(project_id, base_id).list_documents(limit, offset)

    def get_document(self, project_id: UUID, base_id: UUID, document_id: UUID) -> dict:
        return self._repo(project_id, base_id).get_document(document_id)

    def list_chunks(
        self,
        project_id: UUID,
        base_id: UUID,
        document_id: UUID,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict]:
        _page(limit, offset)
        repo = self._repo(project_id, base_id)
        repo.get_document(document_id)
        return repo.select_chunks(
            self.provider, document_id=document_id, limit=limit, offset=offset
        )

    def search_chunks(
        self,
        project_id: UUID,
        base_id: UUID,
        *,
        query: str | None = None,
        keyword: str | None = None,
        source_article_id: UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[dict]:
        _page(limit, offset)
        repo = self._repo(project_id, base_id)
        if query is not None and (not query.strip() or len(query) > 4096):
            raise invalid("Invalid vector search text.")
        if keyword is not None and (
            not keyword.strip() or len(keyword) > 4096 or "\x00" in keyword
        ):
            raise invalid("Invalid keyword filter.")
        vector = self._embed([query])[0] if query is not None else None
        return repo.select_chunks(
            self.provider,
            vector=vector,
            keyword=keyword,
            source_article_id=source_article_id,
            limit=limit,
            offset=offset,
        )

    def get_ingestion_job(self, project_id: UUID, base_id: UUID, job_id: UUID) -> dict:
        return self._repo(project_id, base_id).get_ingestion_job(job_id)
