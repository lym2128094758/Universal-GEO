from uuid import UUID

from alembic import command
from alembic.config import Config

from geo.application.embedding import MockEmbedding
from geo.application.hybrid_retrieval import retrieve
from geo.infrastructure.llm.local_models import EmbeddingRegistry, EmbeddingSpace


def test_wp06_adapter_preserves_previous_vector_and_chunk(wp04, knowledge):
    project = wp04.project()
    pid = UUID(project["project_id"])
    article = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(project),
        headers=wp04.headers("fixture"),
    ).json()["article"]

    class ChangedVersion(MockEmbedding):
        provider_version = "mock-v2"

    original, changed = (
        EmbeddingSpace(MockEmbedding(), "l2"),
        EmbeddingSpace(ChangedVersion(), "l2"),
    )
    registry = EmbeddingRegistry([original, changed])
    assert len(registry.embed_texts(["fixture"], original.space_id)[0]) == 1024
    with knowledge(provider=registry.provider(original.space_id)) as service:
        base = service.create_knowledge_base(pid, "fixture")["knowledge_base_id"]
        job = service.ingest_document(pid, base, version_id=UUID(article["version_id"]))
        assert job["status"] == "succeeded"
        assert (
            service.search_chunks(pid, base, query="fixture")[0]["provider_version"]
            == original.provider.provider_version
        )
    with knowledge(provider=registry.provider(changed.space_id)) as service:
        assert service.search_chunks(pid, base, query="fixture") == []
        assert (
            service.search_chunks(pid, base, keyword="fixture")[0]["content_sha256"]
            == article["content_sha256"]
        )
        assert (
            retrieve(service, pid, base, "fixture", mode="keyword_only")["vector"] == []
        )
    with wp04.db.connect() as db:
        assert (
            db.exec_driver_sql(
                "SELECT count(*) FROM geo_core.knowledge_chunk_embeddings"
            ).scalar_one()
            == 1
        )
    print(
        "WP07 MOCK DEMO | WP06 unified embedding dimension=1024 | original vector retained"
    )


def test_isolated_wp07_migration_roundtrip(db):
    config = Config("alembic.ini")
    command.upgrade(config, "0009_wp07_llm")
    command.downgrade(config, "-1")
    command.upgrade(config, "0009_wp07_llm")
    with db.connect() as conn:
        assert (
            conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
            == "0009_wp07_llm"
        )
