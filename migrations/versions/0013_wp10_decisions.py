"""Append-only Scheme Zero decisions and maintenance-controlled experiment grants."""

from pathlib import Path

from alembic import op

revision = "0013_wp10_decisions"
down_revision = "0012_wp09_registry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE geo_core.article_diagnoses ADD CONSTRAINT wp10_diagnosis_version_identity
          UNIQUE (tenant_id,source_article_id,diagnosis_id,article_version_id);
    """)
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM geo_core.generation_runs WHERE wp10_snapshot IS NOT NULL)
           OR EXISTS (SELECT 1 FROM geo_core.decision_experiment_grants)
           OR EXISTS (SELECT 1 FROM geo_core.optimization_decision_requests)
           THEN RAISE EXCEPTION 'Preserve WP10 decisions and grants before downgrade'; END IF;
        END $$;
        DROP TABLE geo_core.decision_experiment_grants;
        DROP TABLE geo_core.optimization_decision_requests;
        DROP TRIGGER wp10_keep_run ON geo_core.generation_runs;
        DROP FUNCTION geo_core.wp10_keep_run();
        DROP TRIGGER wp10_keep_decision_audit ON geo_core.audit_logs;
        DROP FUNCTION geo_core.wp10_keep_decision_audit();
        DROP INDEX geo_core.wp10_run_lookup;
        ALTER TABLE geo_core.generation_runs
          DROP COLUMN wp10_project_id, DROP COLUMN wp10_article_version_id,
          DROP COLUMN wp10_feature_snapshot_id, DROP COLUMN wp10_snapshot;
        ALTER TABLE geo_core.article_diagnoses DROP CONSTRAINT wp10_diagnosis_version_identity;
        REVOKE SELECT ON geo_core.case_library FROM role_prod_app;
        REVOKE SELECT (query_id,query_cluster_id,tenant_id,created_at) ON geo_core.user_queries FROM role_prod_app;
        REVOKE SELECT,INSERT ON geo_core.generation_runs,geo_core.failure_cases FROM role_prod_app;
    """)
