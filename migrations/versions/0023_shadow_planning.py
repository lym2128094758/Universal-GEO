"""Append-only project-scoped shadow planning runs."""

from alembic import op

revision = "0023_shadow_planning"
down_revision = "0022_exp_isolated"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE geo_core.shadow_planning_runs (
        tenant_id uuid NOT NULL,
        project_id uuid NOT NULL,
        request_id uuid NOT NULL,
        source_article_id uuid NOT NULL,
        original_version_id uuid NOT NULL,
        initial_hash text NOT NULL CHECK (initial_hash ~ '^[a-f0-9]{64}$'),
        result_hash text NOT NULL CHECK (result_hash ~ '^[a-f0-9]{64}$'),
        schema_version text NOT NULL CHECK (schema_version = 'shadow-state-v1'),
        result jsonb NOT NULL CHECK (jsonb_typeof(result)='object'),
        created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY (tenant_id,project_id,request_id),
        FOREIGN KEY (tenant_id,project_id)
            REFERENCES geo_core.content_portfolios(tenant_id,portfolio_id),
        FOREIGN KEY (tenant_id,source_article_id,original_version_id)
            REFERENCES geo_core.article_versions(tenant_id,source_article_id,version_id)
    );
    ALTER TABLE geo_core.shadow_planning_runs ENABLE ROW LEVEL SECURITY;
    ALTER TABLE geo_core.shadow_planning_runs FORCE ROW LEVEL SECURITY;
    CREATE POLICY shadow_project ON geo_core.shadow_planning_runs TO role_prod_app
      USING (tenant_id=nullif(current_setting('geo.tenant_id',true),'')::uuid
        AND project_id=nullif(current_setting('geo.wp11_project_id',true),'')::uuid)
      WITH CHECK (tenant_id=nullif(current_setting('geo.tenant_id',true),'')::uuid
        AND project_id=nullif(current_setting('geo.wp11_project_id',true),'')::uuid
        AND EXISTS (SELECT 1 FROM geo_core.source_articles AS article
            WHERE article.tenant_id=shadow_planning_runs.tenant_id
              AND article.source_article_id=shadow_planning_runs.source_article_id
              AND article.portfolio_id=shadow_planning_runs.project_id));
    GRANT SELECT, INSERT ON geo_core.shadow_planning_runs TO role_prod_app;
    CREATE TRIGGER shadow_keep_history BEFORE UPDATE OR DELETE
      ON geo_core.shadow_planning_runs FOR EACH ROW
      EXECUTE FUNCTION geo_core.wp11_keep_history();
    """)


def downgrade() -> None:
    op.execute("""
    DO $$ BEGIN
      IF EXISTS (SELECT 1 FROM geo_core.shadow_planning_runs) THEN
        RAISE EXCEPTION 'Preserve shadow planning history before downgrade';
      END IF;
    END $$;
    DROP TABLE geo_core.shadow_planning_runs;
    """)
