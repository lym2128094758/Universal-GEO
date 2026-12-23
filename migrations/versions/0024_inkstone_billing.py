"""Separate Intern InkStone points from the existing CNY accounting."""

from alembic import op

revision = "0024_inkstone_billing"
down_revision = "0023_shadow_planning"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE geo_core.llm_prices ADD COLUMN billing_unit text NOT NULL DEFAULT 'CNY'
            CHECK (billing_unit IN ('CNY','INK_POINT'));
        ALTER TABLE geo_core.llm_budget_limits
            ADD COLUMN billing_unit text NOT NULL DEFAULT 'CNY'
                CHECK (billing_unit IN ('CNY','INK_POINT')),
            ADD COLUMN daily_ink_points numeric(24,12) CHECK (daily_ink_points > 0),
            ADD COLUMN monthly_ink_points numeric(24,12) CHECK (monthly_ink_points > 0),
            ADD COLUMN task_ink_points numeric(24,12) CHECK (task_ink_points > 0),
            ALTER COLUMN daily_cny DROP NOT NULL,
            ALTER COLUMN monthly_cny DROP NOT NULL,
            ALTER COLUMN task_cny DROP NOT NULL,
            DROP CONSTRAINT llm_budget_limits_pkey,
            ADD PRIMARY KEY (tenant_id,is_mock,billing_unit),
            ADD CONSTRAINT wp07_limit_units CHECK (
                (billing_unit='CNY' AND daily_cny IS NOT NULL AND monthly_cny IS NOT NULL
                 AND task_cny IS NOT NULL AND daily_ink_points IS NULL AND monthly_ink_points IS NULL AND task_ink_points IS NULL)
                OR (billing_unit='INK_POINT' AND daily_cny IS NULL AND monthly_cny IS NULL
                    AND task_cny IS NULL AND daily_ink_points IS NOT NULL AND monthly_ink_points IS NOT NULL
                    AND task_ink_points IS NOT NULL));
        ALTER TABLE geo_core.cost_ledger
            ADD COLUMN billing_unit text NOT NULL DEFAULT 'CNY'
                CHECK (billing_unit IN ('CNY','INK_POINT')),
            ADD COLUMN reserved_ink_points numeric(24,12) CHECK (reserved_ink_points >= 0),
            ADD COLUMN charged_ink_points numeric(24,12) CHECK (charged_ink_points >= 0),
            ADD CONSTRAINT wp07_charge_units CHECK (
                (billing_unit='CNY' AND reserved_ink_points IS NULL AND charged_ink_points IS NULL)
                OR (billing_unit='INK_POINT' AND reserved_cny=0 AND COALESCE(charged_cny,0)=0
                    AND reserved_ink_points IS NOT NULL
                    AND ((status IN ('settled','released'))=(charged_ink_points IS NOT NULL))));
        GRANT UPDATE (charged_ink_points) ON geo_core.cost_ledger TO role_prod_app;
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM geo_core.cost_ledger WHERE billing_unit='INK_POINT')
                OR EXISTS (SELECT 1 FROM geo_core.llm_prices WHERE billing_unit='INK_POINT')
                OR EXISTS (SELECT 1 FROM geo_core.llm_budget_limits WHERE billing_unit='INK_POINT')
            THEN RAISE EXCEPTION 'Preserve InkStone budget, price and audit history before downgrade';
            END IF;
        END $$;
        ALTER TABLE geo_core.cost_ledger DROP CONSTRAINT wp07_charge_units,
            DROP COLUMN billing_unit, DROP COLUMN reserved_ink_points, DROP COLUMN charged_ink_points;
        ALTER TABLE geo_core.llm_budget_limits DROP CONSTRAINT wp07_limit_units,
            DROP CONSTRAINT llm_budget_limits_pkey, ADD PRIMARY KEY (tenant_id,is_mock),
            ALTER COLUMN daily_cny SET NOT NULL, ALTER COLUMN monthly_cny SET NOT NULL,
            ALTER COLUMN task_cny SET NOT NULL, DROP COLUMN billing_unit,
            DROP COLUMN daily_ink_points, DROP COLUMN monthly_ink_points, DROP COLUMN task_ink_points;
        ALTER TABLE geo_core.llm_prices DROP COLUMN billing_unit;
    """)
