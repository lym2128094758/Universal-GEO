"""Scoped, time-bound WP08 features with atomic scalar evidence columns."""

from pathlib import Path

from alembic import op

revision = "0011_wp08_feature_scope"
down_revision = "0010_wp08_diagnosis"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM geo_core.feature_values WHERE scope IS NOT NULL)
          THEN RAISE EXCEPTION 'Preserve WP08 scoped feature snapshots before downgrade'; END IF;
        END $$;
        DROP INDEX geo_core.wp08_diagnosis_scoped_feature, geo_core.wp08_scoped_feature_pit,
          geo_core.wp08_scoped_feature_identity, geo_core.wp08_legacy_feature_identity,
          geo_core.wp08_diagnosis_feature;
        ALTER TABLE geo_core.feature_values DROP CONSTRAINT wp08_complete_evidence,
          DROP COLUMN f_ev_dir_01,
          DROP COLUMN f_ev_dir_02,
          DROP COLUMN f_ev_dir_03,
          DROP COLUMN f_ev_dir_04,
          DROP COLUMN f_ev_ctx_01,
          DROP COLUMN f_ev_ctx_02,
          DROP COLUMN f_ev_ctx_03,
          DROP COLUMN f_ev_ctx_04,
          DROP COLUMN f_ev_ctx_05,
          DROP COLUMN f_ev_ctx_06,
          DROP COLUMN f_ev_ctx_07,
          DROP COLUMN f_ev_ctx_08,
          DROP COLUMN scope_key, DROP COLUMN scope, DROP COLUMN article_version_id,
          DROP COLUMN manifest_version, DROP COLUMN available_at, DROP COLUMN provenance;
        ALTER TABLE geo_core.article_diagnoses DROP CONSTRAINT wp08_diagnosis_version_identity;
        CREATE UNIQUE INDEX wp08_diagnosis_feature ON geo_core.feature_values(diagnosis_id,feature_id)
          WHERE diagnosis_id IS NOT NULL;
        ALTER TABLE geo_core.feature_values
          ADD CONSTRAINT feature_values_feature_id_source_article_id_feature_version_key
          UNIQUE (feature_id, source_article_id, feature_version, as_of_ts);
    """)
