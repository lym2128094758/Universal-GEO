"""Queue bounded, scoped review suggestions without changing strategy state."""

from alembic import op

revision = "0019_wp09r1_review_queue"
down_revision = "0018_wp13a_verification"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE geo_core.strategy_review_jobs (
            job_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL,
            strategy_id text NOT NULL,
            strategy_version text NOT NULL,
            platform_id text NOT NULL,
            policy_version integer NOT NULL,
            model_version text NOT NULL DEFAULT '',
            reason text NOT NULL CHECK (length(reason) BETWEEN 1 AND 80),
            status text NOT NULL DEFAULT 'PENDING'
                CHECK (status IN ('PENDING','RUNNING','DONE','FAILED')),
            available_at timestamptz NOT NULL,
            lease_until timestamptz,
            attempt integer NOT NULL DEFAULT 0 CHECK (attempt BETWEEN 0 AND 5),
            evidence_ref text,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            history jsonb NOT NULL DEFAULT '[]',
            CHECK ((status='RUNNING')=(lease_until IS NOT NULL)),
            UNIQUE(tenant_id,strategy_id,strategy_version,platform_id,policy_version,model_version,reason),
            FOREIGN KEY(tenant_id,strategy_id,strategy_version,platform_id,policy_version)
              REFERENCES geo_core.strategy_use_policies
                (tenant_id,strategy_id,strategy_version,platform_id,policy_version)
        );
        ALTER TABLE geo_core.strategy_review_jobs ENABLE ROW LEVEL SECURITY;
        ALTER TABLE geo_core.strategy_review_jobs FORCE ROW LEVEL SECURITY;
        CREATE POLICY wp09r1_review_tenant ON geo_core.strategy_review_jobs TO role_prod_app
          USING (tenant_id=NULLIF(current_setting('geo.tenant_id',true),'')::uuid);
        GRANT SELECT, INSERT ON geo_core.strategy_review_jobs TO role_prod_app;
        GRANT UPDATE(status,available_at,lease_until,attempt,evidence_ref,history)
          ON geo_core.strategy_review_jobs TO role_prod_app;
        CREATE INDEX wp09r1_review_due ON geo_core.strategy_review_jobs
          (tenant_id,platform_id,available_at) WHERE status IN ('PENDING','RUNNING');
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM geo_core.strategy_review_jobs LIMIT 1)
          THEN RAISE EXCEPTION 'Preserve strategy review history before downgrade'; END IF;
        END $$;
        DROP TABLE geo_core.strategy_review_jobs;
    """)
