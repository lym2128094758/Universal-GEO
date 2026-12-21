"""Enforce the WP03 discovery boundary and replay stable catalog seeds."""

from pathlib import Path

from alembic import op

revision = "0004_wp03_acceptance"
down_revision = "0003_transition_evidence"
branch_labels = None
depends_on = None

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def upgrade() -> None:
    for name in ("db_roles.sql", "db_seed.sql"):
        op.execute((SCRIPTS / name).read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("GRANT USAGE ON SCHEMA geo_core TO role_discovery_ro")
    op.execute(
        "GRANT SELECT ON geo_core.industries, geo_core.ai_platforms, geo_core.embedding_spaces "
        "TO role_discovery_ro"
    )
    # The seeds already belong to 0002 and must survive this downgrade.
