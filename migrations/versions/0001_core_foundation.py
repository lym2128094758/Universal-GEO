"""WP03 foundational geo_core tables."""

from pathlib import Path

from alembic import op

revision = "0001_core_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        Path(__file__).with_name("0001_core_foundation.sql").read_text(encoding="utf-8")
    )


def downgrade() -> None:
    op.execute("DROP SCHEMA geo_discovery RESTRICT")
    op.execute(
        "DROP TABLE geo_core.controlled_experiments, geo_core.geo_strategies, "
        "geo_core.factual_claims, geo_core.article_versions, geo_core.source_articles, "
        "geo_core.content_portfolios, geo_core.client_materials, geo_core.tenants"
    )
    op.execute("DROP FUNCTION geo_core.enforce_article_version_chain()")
    op.execute("DROP FUNCTION geo_core.freeze_strategy_definition()")
    op.execute("DROP TYPE geo_core.strategy_lifecycle_enum")
    op.execute("DROP SCHEMA geo_core RESTRICT")
