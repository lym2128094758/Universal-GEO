"""Add tenant model authorization, prices, budgets and durable attempt accounting."""

from pathlib import Path

from alembic import op

revision = "0009_wp07_llm"
down_revision = "0008_wp06b_governance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM geo_core.cost_ledger)
             OR EXISTS (SELECT 1 FROM geo_core.llm_budget_limits)
             OR EXISTS (SELECT 1 FROM geo_core.llm_external_grants)
             OR EXISTS (SELECT 1 FROM geo_core.llm_prices)
             OR EXISTS (SELECT 1 FROM geo_core.tenants WHERE allow_external_llm)
          THEN RAISE EXCEPTION 'Preserve WP07 audit and configuration before downgrade'; END IF;
        END $$;
        DROP TABLE geo_core.cost_ledger, geo_core.llm_external_grants,
            geo_core.llm_budget_limits, geo_core.llm_prices;
        REVOKE SELECT ON geo_core.llm_models, geo_core.generation_runs, geo_core.tenants FROM role_prod_app;
        ALTER TABLE geo_core.tenants DROP COLUMN allow_external_llm;
    """)
