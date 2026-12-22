"""Distinguish approved technical work orders from no-op generations."""

from alembic import op

revision = "0017_wp12b1_work_orders"
down_revision = "0016_wp12_generation"
branch_labels = None
depends_on = None


def _statuses(technical: bool) -> None:
    extra = ",'TECHNICAL_TICKET'" if technical else ""
    op.execute(f"""
        ALTER TABLE geo_core.wp12_generation_attempts DROP CONSTRAINT wp12_generation_attempts_status_check,
          ADD CONSTRAINT wp12_generation_attempts_status_check
            CHECK(status IN ('SUCCEEDED','NO_OP','FAILED'{extra}));
        DROP INDEX geo_core.wp12_generation_single_success;
        CREATE UNIQUE INDEX wp12_generation_single_success
          ON geo_core.wp12_generation_attempts(plan_id)
          WHERE status IN ('SUCCEEDED','NO_OP'{extra});
    """)


def upgrade() -> None:
    _statuses(True)


def downgrade() -> None:
    op.execute("""
      DO $$ BEGIN
        IF EXISTS (SELECT FROM geo_core.wp12_generation_attempts WHERE status='TECHNICAL_TICKET')
        THEN RAISE EXCEPTION 'Preserve technical work order receipts before downgrade'; END IF;
      END $$;
    """)
    _statuses(False)
