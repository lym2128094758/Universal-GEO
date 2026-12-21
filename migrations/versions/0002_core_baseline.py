"""Complete the V1.0 PostgreSQL core schema."""

import re
from pathlib import Path

from alembic import op

revision = "0002_core_baseline"
down_revision = "0001_core_foundation"
branch_labels = None
depends_on = None

DDL = Path(__file__).with_suffix(".sql")


def upgrade() -> None:
    op.execute(DDL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("REVOKE USAGE, CREATE ON SCHEMA geo_discovery FROM role_discovery_ro")
    op.execute(
        "REVOKE USAGE ON SCHEMA geo_core FROM role_prod_app, role_trainer_ro, role_discovery_ro"
    )
    op.execute(
        "REVOKE ALL ON geo_core.content_portfolios, geo_core.source_articles, "
        "geo_core.article_versions, geo_core.controlled_experiments, geo_core.geo_strategies, "
        "geo_core.factual_claims, geo_core.client_materials FROM role_prod_app"
    )
    tables = re.findall(
        r"^CREATE TABLE geo_core\.(\w+)", DDL.read_text(encoding="utf-8"), re.MULTILINE
    )
    op.execute(
        "DROP TABLE " + ", ".join(f"geo_core.{table}" for table in reversed(tables))
    )
    op.execute("DROP TYPE geo_core.surface_type_enum, geo_core.decision_mechanism_enum")
