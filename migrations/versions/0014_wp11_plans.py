"""Persist versioned OptimizationPlan archives and reviewer attestations."""

from pathlib import Path

from alembic import op

revision = "0014_wp11_plans"
down_revision = "0013_wp10_decisions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM geo_core.optimization_plans)
            THEN RAISE EXCEPTION 'Preserve WP11 plan archives before downgrade'; END IF;
        END $$;
        DROP TRIGGER wp11_keep_audit ON geo_core.audit_logs;
        DROP TABLE geo_core.optimization_plan_reviews;
        DROP TABLE geo_core.optimization_plans;
        DROP FUNCTION geo_core.wp11_keep_history();
        DROP FUNCTION geo_core.wp11_keep_revision_link();
        ALTER TABLE geo_core.generation_runs DROP CONSTRAINT wp11_run_identity;
    """)
