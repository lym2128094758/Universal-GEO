"""Version-bound diagnostics and feature values."""

from pathlib import Path

from alembic import op
from sqlalchemy import text

from geo.features.manifest import manifest

revision = "0010_wp08_diagnosis"
down_revision = "0009_wp07_llm"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))
    config = manifest()
    for item in config["features"]:
        op.execute(
            text("""
            INSERT INTO geo_core.feature_registry(feature_id,manifest_version,feature_group,direction_sign,code_git_sha,manifest_sha256)
            VALUES (:id,:version,:group,:direction,'wp08-uncommitted',:digest)
        """).bindparams(
                id=item["feature_id"],
                version=config["manifest_version"],
                group=item["feature_group"],
                direction=item["direction"],
                digest=config["content_sha256"],
            )
        )


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS(SELECT 1 FROM geo_core.article_diagnoses WHERE article_version_id IS NOT NULL)
            THEN RAISE EXCEPTION 'Preserve WP08 snapshots before downgrade'; END IF;
        END $$;
        REVOKE SELECT,INSERT ON geo_core.article_diagnoses,geo_core.feature_values FROM role_prod_app;
        REVOKE SELECT ON geo_core.feature_registry FROM role_prod_app;
        DROP POLICY wp08_feature_tenant ON geo_core.feature_values;
        ALTER TABLE geo_core.feature_values NO FORCE ROW LEVEL SECURITY;
        ALTER TABLE geo_core.feature_values DISABLE ROW LEVEL SECURITY;
        ALTER TABLE geo_core.feature_values DROP COLUMN tenant_id, DROP COLUMN diagnosis_id,
            DROP COLUMN value_jsonb, DROP COLUMN availability;
        ALTER TABLE geo_core.article_diagnoses DROP COLUMN article_version_id, DROP COLUMN decided_at,
            DROP COLUMN manifest_version, DROP COLUMN manifest_sha256, DROP COLUMN snapshot_jsonb,
            DROP COLUMN trace_id, DROP COLUMN diagnosis_status;
        DELETE FROM geo_core.feature_registry WHERE manifest_sha256 IS NOT NULL;
        ALTER TABLE geo_core.feature_registry DROP COLUMN manifest_sha256;
    """)
