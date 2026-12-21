"""Project knowledge, provenance and ingestion jobs."""

from pathlib import Path

from alembic import op

revision = "0007_wp06_knowledge"
down_revision = "0006_wp05_retention"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM geo_core.knowledge_bases) THEN
                RAISE EXCEPTION 'Preserve knowledge data and ingestion history before downgrade';
            END IF;
        END $$;
        DROP TABLE geo_core.knowledge_ingestion_jobs, geo_core.knowledge_chunk_embeddings,
          geo_core.knowledge_chunks, geo_core.knowledge_document_versions,
          geo_core.knowledge_documents, geo_core.knowledge_bases;
        ALTER TABLE geo_core.source_articles DROP CONSTRAINT wp06_article_project;
    """)
