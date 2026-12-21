from pathlib import Path
from uuid import UUID

from geo.application.content_models import ArticleImport
from geo.application.embedding import MockEmbedding


class InvalidMock(MockEmbedding):
    def embed_texts(self, texts):
        return [[1.0] for _ in texts]


def test_batch_text_markdown_html_and_object_uri(
    wp04, knowledge, tmp_path: Path
) -> None:
    project = UUID(wp04.project()["project_id"])
    folder = tmp_path / "fixtures"
    folder.mkdir()
    for name, body in {
        "plain.txt": "Plain fixture",
        "guide.md": "# Heading\n\nMarkdown fixture",
        "page.html": "<article><p>HTML fixture</p></article>",
    }.items():
        (folder / name).write_text(body, encoding="utf-8")
    with knowledge() as service:
        base = service.create_knowledge_base(project, "batch")["knowledge_base_id"]
        jobs = service.ingest_directory(project, base, folder, allowed_root=tmp_path)
        assert [job["status"] for job in jobs] == ["succeeded"] * 3, jobs
        docs = service.list_documents(project, base)
        assert len(docs) == 3
        chunks = service.search_chunks(project, base, keyword="HTML fixture")
        assert chunks[0]["chunk_text"] == "HTML fixture"
        duplicate = service.ingest_document(
            project, base, object_uri=chunks[0]["source_uri"]
        )
        assert duplicate["status"] == "succeeded"
        assert duplicate["knowledge_version_id"] == chunks[0]["knowledge_version_id"]


def test_invalid_embedding_rolls_back_and_safe_retry(wp04, knowledge) -> None:
    project = UUID(wp04.project()["project_id"])
    upload = ArticleImport(
        project_id=project,
        title="fixture",
        input_format="text",
        content="Retry fixture",
    )
    with knowledge(provider=InvalidMock()) as service:
        base = service.create_knowledge_base(project, "retry")["knowledge_base_id"]
        failed = service.ingest_document(project, base, article=upload)
        assert failed["status"] == "failed" and failed["failure_stage"] == "embedding"
        assert failed["error_code"] == "ERR_EMBEDDING_UNAVAILABLE"
        assert service.list_documents(project, base) == []
    with wp04.db.connect() as db:
        for name in (
            "source_articles",
            "article_versions",
            "knowledge_chunks",
            "knowledge_chunk_embeddings",
        ):
            assert (
                db.exec_driver_sql(f"SELECT count(*) FROM geo_core.{name}").scalar_one()
                == 0
            )
    with knowledge() as service:
        assert (
            service.get_ingestion_job(project, base, failed["job_id"])["status"]
            == "failed"
        )
        attempt = service.ingest_document(project, base, article=upload)
        replay = service.ingest_document(project, base, article=upload)
        assert attempt["status"] == "succeeded", attempt
        assert replay["knowledge_version_id"] == attempt["knowledge_version_id"]
        assert len(service.search_chunks(project, base, keyword="Retry fixture")) == 1


def test_legacy_version_has_explicit_backfill_status(wp04, knowledge) -> None:
    project = UUID(wp04.project()["project_id"])
    with wp04.db.begin() as db:
        source = db.exec_driver_sql(
            """
            INSERT INTO geo_core.source_articles(tenant_id,portfolio_id,title,raw_body_uri,raw_html_uri,content_sha256)
            VALUES (%s,%s,'legacy','fixture:legacy','fixture:legacy',repeat('a',64)) RETURNING source_article_id
        """,
            (wp04.tenants[0], project),
        ).scalar_one()
        version = db.exec_driver_sql(
            """
            INSERT INTO geo_core.article_versions(tenant_id,source_article_id,origin_type,content_markdown)
            VALUES (%s,%s,'human_original','legacy') RETURNING version_id
        """,
            (wp04.tenants[0], source),
        ).scalar_one()
    with knowledge() as service:
        base = service.create_knowledge_base(project, "legacy")["knowledge_base_id"]
        job = service.ingest_document(project, base, version_id=version)
        assert (
            job["status"] == "backfill_required" and job["failure_stage"] == "retention"
        )
        assert job["error_code"] == "ERR_P0_BACKFILL_REQUIRED"
        assert service.list_documents(project, base) == []
