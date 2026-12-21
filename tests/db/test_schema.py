"""Catalog verification independent of the migration SQL."""

from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Engine

BASELINE_TABLES = {
    "tenants",
    "client_materials",
    "factual_claims",
    "content_portfolios",
    "source_articles",
    "article_versions",
    "embedding_spaces",
    "content_chunks",
    "chunk_embeddings",
    "geo_strategies",
    "strategy_graph_edges",
    "generation_runs",
    "ai_responses",
    "async_jobs",
    "audit_logs",
    "industries",
    "brands",
    "products_services",
    "external_sources",
    "query_clusters",
    "user_queries",
    "ai_platforms",
    "publish_channels",
    "llm_models",
    "prompt_templates",
    "article_diagnoses",
    "verification_audits",
    "published_pages",
    "monitoring_jobs",
    "response_citations",
    "controlled_experiments",
    "performance_metrics",
    "failure_cases",
    "case_library",
    "lineage_edges",
    "propagation_edges",
    "feature_registry",
    "feature_values",
    "training_datasets",
    "model_registry",
}


def test_exact_baseline_inventory_and_empty_discovery(migrated_db: Engine) -> None:
    with migrated_db.connect() as connection:
        run = connection.exec_driver_sql
        assert run("SHOW server_version_num").scalar_one().startswith("18")
        actual = set(
            run("SELECT tablename FROM pg_tables WHERE schemaname='geo_core'").scalars()
        )
        assert actual == BASELINE_TABLES | {
            "strategy_transition_evidence",
            "ai_responses_default",
        }
        assert run("SELECT to_regnamespace('geo_discovery') IS NOT NULL").scalar_one()
        assert (
            run("""SELECT count(*) FROM pg_class c JOIN pg_namespace n ON c.relnamespace=n.oid
                      WHERE n.nspname='geo_discovery'""").scalar_one()
            == 0
        )
        assert {"vector", "btree_gist", "pgcrypto"} <= set(
            run("SELECT extname FROM pg_extension").scalars()
        )
        assert run("SELECT '[1,0]'::halfvec <-> '[0,0]'::halfvec").scalar_one() == 1
        unprotected = (
            run("""
            SELECT c.relname FROM pg_class c
            JOIN pg_namespace n ON n.oid=c.relnamespace
            JOIN pg_attribute a ON a.attrelid=c.oid AND a.attname='tenant_id'
            WHERE n.nspname='geo_core' AND c.relkind IN ('r','p') AND NOT a.attisdropped
              AND NOT (c.relrowsecurity AND c.relforcerowsecurity AND EXISTS (
                  SELECT 1 FROM pg_policy p WHERE p.polrelid=c.oid AND p.polname='tenant_isolation'
              ))
        """)
            .scalars()
            .all()
        )
        assert unprotected == []


def test_latest_revision_can_downgrade_and_reapply(migrated_db: Engine) -> None:
    config = Config("alembic.ini")
    for target, expected in (
        ("-1", "0003_transition_evidence"),
        ("0004_wp03_acceptance", "0004_wp03_acceptance"),
    ):
        if target == "-1":
            command.downgrade(config, target)
        else:
            command.upgrade(config, target)
        with migrated_db.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT version_num FROM alembic_version"
                ).scalar_one()
                == expected
            )
