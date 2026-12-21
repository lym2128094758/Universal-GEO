import os
from hashlib import sha256
from pathlib import Path
from uuid import UUID

import pytest

from geo.application.content_models import ArticleImport


def test_vector_keywords_provenance_and_p0_tamper(wp04, knowledge) -> None:
    project = UUID(wp04.project()["project_id"])
    with knowledge() as service:
        base = service.create_knowledge_base(project, "retrieval")["knowledge_base_id"]
        for title, body in (("red", "apple red"), ("blue", "ocean blue")):
            job = service.ingest_document(
                project,
                base,
                article=ArticleImport(
                    project_id=project, title=title, input_format="text", content=body
                ),
            )
            assert job["status"] == "succeeded", job
        results = service.search_chunks(project, base, query="apple red")
        hit = results[0]
        assert len(results) == 2 and hit["chunk_text"] == "apple red"
        assert hit["similarity"] == pytest.approx(1.0, abs=1e-5)
        assert hit["embedding_dimension"] == 1024 and hit["is_mock"] is True
        assert hit["knowledge_base_id"] == base and hit["root_family_id"]
        assert hit["content_sha256"] == sha256(b"apple red").hexdigest()
        assert hit["chunk_sha256"] == sha256(hit["chunk_text"].encode()).hexdigest()
        assert (
            service.search_chunks(project, base, keyword="OCEAN")[0]["chunk_text"]
            == "ocean blue"
        )
        assert (
            service.search_chunks(
                project, base, source_article_id=hit["source_article_id"]
            )[0]["knowledge_chunk_id"]
            == hit["knowledge_chunk_id"]
        )
        path = Path(os.environ["GEO_OBJECT_ROOT"]) / hit["source_uri"].removeprefix(
            "geo-local://"
        )
        (path / "payload").write_bytes(b"modified")
        rejected = service.ingest_document(
            project, base, version_id=hit["article_version_id"]
        )
        assert (
            rejected["status"] == "failed" and rejected["failure_stage"] == "retention"
        )
        assert rejected["error_code"] == "ERR_GATE_BLOCKED"
