"""Add approved strategy transition evidence and protect its audit trail."""

from pathlib import Path

from alembic import op

revision = "0003_transition_evidence"
down_revision = "0002_core_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("""DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM geo_core.strategy_transition_evidence)
            OR EXISTS (SELECT 1 FROM geo_core.audit_logs WHERE action_type = 'STRATEGY_TRANSITION')
            THEN
                RAISE EXCEPTION 'Downgrade would remove transition evidence or audit protection';
            END IF;
        END; $$""")
    op.execute(
        "DROP TRIGGER require_strategy_transition_audit ON geo_core.geo_strategies"
    )
    op.execute("DROP FUNCTION geo_core.require_strategy_transition_audit()")
    op.execute("DROP TRIGGER retain_strategy_transition_audit ON geo_core.audit_logs")
    op.execute("DROP FUNCTION geo_core.retain_strategy_transition_audit()")
    op.execute("DROP INDEX geo_core.strategy_transition_evidence_consumed")
    op.execute("DROP TABLE geo_core.strategy_transition_evidence")
