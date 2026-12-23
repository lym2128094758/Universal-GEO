"""Append-only experiment runs separate from the legacy simulation ledger."""

from alembic import op

revision = "0022_exp_isolated"
down_revision = "0021_infra_sim_observations"
branch_labels = None
depends_on = None

TABLES = (
    "exp_runs",
    "exp_events",
    "exp_assignments",
    "exp_observations",
    "exp_attempts",
    "exp_results",
)


def upgrade() -> None:
    op.execute("""
    CREATE TABLE geo_core.exp_runs (
        tenant_id uuid NOT NULL, project_id uuid NOT NULL, run_id uuid NOT NULL,
        experiment_id uuid NOT NULL, revision integer NOT NULL CHECK (revision > 0),
        environment text NOT NULL CHECK (environment IN ('E0','E1','E2','E3')),
        source text NOT NULL CHECK (source IN ('SIMULATED','OFFLINE_LOCAL')),
        prereg_hash text NOT NULL CHECK (prereg_hash ~ '^[a-f0-9]{64}$'),
        manifest jsonb NOT NULL CHECK (jsonb_typeof(manifest)='object'),
        created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(tenant_id, project_id, run_id),
        UNIQUE(tenant_id, project_id, experiment_id, revision),
        FOREIGN KEY(tenant_id, project_id) REFERENCES geo_core.content_portfolios(tenant_id, portfolio_id)
    );
    CREATE TABLE geo_core.exp_events (
        tenant_id uuid NOT NULL, project_id uuid NOT NULL, run_id uuid NOT NULL,
        sequence integer NOT NULL CHECK (sequence > 0),
        state text NOT NULL CHECK (state IN ('DRAFT','REGISTERED','PENDING_APPROVAL',
            'APPROVED','RUNNING','PAUSED','COMPLETED','INVALIDATED','TERMINATED','ARCHIVED')),
        actor text NOT NULL CHECK (btrim(actor)<>''),
        reason text NOT NULL CHECK (btrim(reason)<>''),
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(tenant_id, project_id, run_id, sequence),
        FOREIGN KEY(tenant_id, project_id, run_id)
            REFERENCES geo_core.exp_runs(tenant_id, project_id, run_id)
    );
    CREATE TABLE geo_core.exp_assignments (
        tenant_id uuid NOT NULL, project_id uuid NOT NULL, run_id uuid NOT NULL,
        assignment_id uuid NOT NULL, family_id uuid NOT NULL, article_version_id uuid,
        arm_id text, assigned_at timestamptz NOT NULL, hold_reason text,
        decision_mechanism text NOT NULL,
        exploration_prob double precision,
        PRIMARY KEY(tenant_id, project_id, run_id, assignment_id),
        UNIQUE NULLS NOT DISTINCT (tenant_id, project_id, run_id, family_id, arm_id),
        UNIQUE(tenant_id, project_id, run_id, assignment_id, article_version_id),
        FOREIGN KEY(tenant_id, project_id, run_id)
            REFERENCES geo_core.exp_runs(tenant_id, project_id, run_id),
        CHECK ((arm_id IS NULL AND article_version_id IS NULL AND hold_reason IS NOT NULL)
            OR (arm_id IS NOT NULL AND article_version_id IS NOT NULL AND hold_reason IS NULL)),
        CHECK ((decision_mechanism='deterministic_rule' AND exploration_prob IS NULL)
            OR (decision_mechanism='randomized_experiment' AND arm_id IS NOT NULL
                AND exploration_prob IS NOT NULL AND exploration_prob > 0 AND exploration_prob <= 1))
    );
    CREATE TABLE geo_core.exp_observations (
        tenant_id uuid NOT NULL, project_id uuid NOT NULL, run_id uuid NOT NULL,
        assignment_id uuid NOT NULL, article_version_id uuid NOT NULL,
        query_id text NOT NULL, repeat_index integer NOT NULL CHECK (repeat_index >= 0),
        payload jsonb NOT NULL CHECK (jsonb_typeof(payload)='object'),
        request_id uuid NOT NULL,
        PRIMARY KEY(tenant_id, project_id, run_id, assignment_id, query_id, repeat_index),
        UNIQUE(tenant_id, project_id, run_id, request_id),
        FOREIGN KEY(tenant_id, project_id, run_id, assignment_id, article_version_id)
            REFERENCES geo_core.exp_assignments(tenant_id, project_id, run_id, assignment_id, article_version_id)
    );
    CREATE TABLE geo_core.exp_results (
        tenant_id uuid NOT NULL, project_id uuid NOT NULL, run_id uuid NOT NULL,
        result_hash text NOT NULL CHECK (result_hash ~ '^[a-f0-9]{64}$'),
        payload jsonb NOT NULL CHECK (jsonb_typeof(payload)='object'),
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(tenant_id, project_id, run_id),
        FOREIGN KEY(tenant_id, project_id, run_id)
            REFERENCES geo_core.exp_runs(tenant_id, project_id, run_id)
    );
    CREATE TABLE geo_core.exp_attempts (
        tenant_id uuid NOT NULL, project_id uuid NOT NULL, run_id uuid NOT NULL,
        request_id uuid NOT NULL, attempt integer NOT NULL CHECK (attempt > 0),
        status text NOT NULL CHECK (status IN ('FAILED','SUCCEEDED')),
        detail text NOT NULL,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(tenant_id, project_id, run_id, request_id, attempt),
        FOREIGN KEY(tenant_id, project_id, run_id)
            REFERENCES geo_core.exp_runs(tenant_id, project_id, run_id)
    );
    """)
    for table in TABLES:
        op.execute(f"""
            ALTER TABLE geo_core.{table} ENABLE ROW LEVEL SECURITY;
            ALTER TABLE geo_core.{table} FORCE ROW LEVEL SECURITY;
            CREATE POLICY exp_project ON geo_core.{table} TO role_prod_app
              USING (tenant_id=nullif(current_setting('geo.tenant_id',true),'')::uuid
                AND project_id=nullif(current_setting('geo.wp11_project_id',true),'')::uuid);
            GRANT SELECT, INSERT ON geo_core.{table} TO role_prod_app;
        """)


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"""
            DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM geo_core.{table}) THEN
                    RAISE EXCEPTION 'Preserve experiment history before downgrade';
                END IF;
            END $$;
            DROP TABLE geo_core.{table};
        """)
