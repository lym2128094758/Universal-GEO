"""Add project metadata and tenant-scoped request replay."""

from pathlib import Path

from alembic import op

revision = "0005_wp04_content"
down_revision = "0004_wp03_acceptance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM geo_core.project_write_requests)
            OR EXISTS (
                SELECT 1 FROM geo_core.content_portfolios
                WHERE description <> '' OR status <> 'active' OR updated_at IS NOT NULL
                    OR industry_id IS NOT NULL OR brand_id IS NOT NULL OR product_id IS NOT NULL
                    OR target_platform_ids <> '{}' OR project_config <> '{}'::jsonb
            ) THEN
                RAISE EXCEPTION 'WP04 project or replay data must be preserved before downgrade';
            END IF;
        END;
        $$;
        DROP TABLE geo_core.project_write_requests;
        DROP INDEX geo_core.ux_article_versions_content_sha256;
        DROP INDEX geo_core.ix_article_versions_tenant_content_sha256;
        REVOKE SELECT ON geo_core.brands, geo_core.products_services FROM role_prod_app;
        ALTER TABLE geo_core.content_portfolios
            DROP COLUMN description, DROP COLUMN status, DROP COLUMN updated_at,
            DROP COLUMN industry_id, DROP COLUMN brand_id, DROP COLUMN product_id,
            DROP COLUMN target_platform_ids, DROP COLUMN project_config;
        ALTER TABLE geo_core.brands DROP CONSTRAINT wp04_brand_tenant_key;
        ALTER TABLE geo_core.products_services DROP CONSTRAINT wp04_product_tenant_brand_key;
    """)
