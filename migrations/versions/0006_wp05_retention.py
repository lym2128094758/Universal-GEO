"""Persist WP05 object manifests and version lineage."""

from pathlib import Path

from alembic import op

revision = "0006_wp05_retention"
down_revision = "0005_wp04_content"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM geo_core.retained_article_objects) THEN
                RAISE EXCEPTION 'Preserve WP05 object manifests before downgrade';
            END IF;
        END $$;
        DROP TRIGGER require_retained_raw ON geo_core.article_versions;
        DROP FUNCTION geo_core.require_retained_raw();
        DROP TRIGGER append_version_lineage ON geo_core.article_versions;
        DROP FUNCTION geo_core.append_version_lineage();
        DROP TRIGGER validate_version_lineage ON geo_core.lineage_edges;
        DROP TRIGGER freeze_version_lineage ON geo_core.lineage_edges;
        DROP FUNCTION geo_core.validate_version_lineage();
        DROP FUNCTION geo_core.freeze_version_lineage();
        DELETE FROM geo_core.lineage_edges WHERE relation_type='VERSION_PARENT' AND tenant_id IS NOT NULL;
        REVOKE SELECT, INSERT ON geo_core.lineage_edges FROM role_prod_app;
        DROP POLICY tenant_isolation ON geo_core.lineage_edges;
        ALTER TABLE geo_core.lineage_edges NO FORCE ROW LEVEL SECURITY;
        ALTER TABLE geo_core.lineage_edges DISABLE ROW LEVEL SECURITY;
        DROP INDEX geo_core.ux_version_parent_edge;
        ALTER TABLE geo_core.lineage_edges DROP COLUMN tenant_id;
        DROP TABLE geo_core.retained_article_objects;
        DROP FUNCTION geo_core.validate_retained_object();
        ALTER TABLE geo_core.source_articles DROP CONSTRAINT wp05_source_family;
    """)
