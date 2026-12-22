"""Add immutable, project-scoped isolated generation receipts."""

from pathlib import Path

from alembic import op

revision = "0016_wp12_generation"
down_revision = "0015_wp11r1_query_context"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT FROM geo_core.wp12_generation_attempts)
          THEN RAISE EXCEPTION 'Preserve generation receipts before downgrade'; END IF;
        END $$;
        DROP TRIGGER wp12_keep_generation_audit ON geo_core.audit_logs;
        DROP TABLE geo_core.wp12_generation_attempts;
    """)
