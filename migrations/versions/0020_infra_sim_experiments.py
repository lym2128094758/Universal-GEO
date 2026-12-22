"""Append-only isolated experiment registry and allocations."""

from alembic import op

revision = "0020_infra_sim_experiments"
down_revision = "0019_wp09r1_review_queue"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE geo_core.infra_sim_experiments (
            tenant_id uuid NOT NULL, project_id uuid NOT NULL, experiment_id uuid NOT NULL,
            config jsonb NOT NULL CHECK (jsonb_typeof(config)='object'),
            created_by text NOT NULL CHECK (length(btrim(created_by))>0),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (tenant_id, project_id, experiment_id),
            FOREIGN KEY (tenant_id, project_id) REFERENCES geo_core.content_portfolios (tenant_id, portfolio_id)
        );
        CREATE TABLE geo_core.infra_sim_experiment_events (
            tenant_id uuid NOT NULL, project_id uuid NOT NULL, experiment_id uuid NOT NULL,
            revision integer NOT NULL CHECK (revision > 0),
            phase text NOT NULL CHECK (phase IN
               ('DRAFT','REGISTERED','APPROVED','READY','RUNNING','PAUSED','STOPPED','COLLECTING','ANALYZING','SETTLED','HARM','ARCHIVED')),
            preregistration_hash text CHECK (preregistration_hash ~ '^[a-f0-9]{64}$'),
            actor text NOT NULL CHECK (length(btrim(actor))>0),
            reason text NOT NULL CHECK (length(btrim(reason))>0),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (tenant_id, project_id, experiment_id, revision),
            FOREIGN KEY (tenant_id, project_id, experiment_id)
              REFERENCES geo_core.infra_sim_experiments (tenant_id, project_id, experiment_id),
            CHECK ((preregistration_hash IS NULL)=(phase='DRAFT'))
        );
        CREATE TABLE geo_core.infra_sim_assignments (
            tenant_id uuid NOT NULL, project_id uuid NOT NULL, experiment_id uuid NOT NULL,
            family_id uuid NOT NULL, arm_id text NOT NULL,
            allocation_probability double precision CHECK (allocation_probability > 0 AND allocation_probability <= 1),
            stratum text NOT NULL DEFAULT '', pair_id uuid, pair_side integer CHECK (pair_side IN (0,1)),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (tenant_id, project_id, experiment_id, family_id),
            UNIQUE (tenant_id, project_id, experiment_id, pair_id, pair_side),
            FOREIGN KEY (tenant_id, project_id, experiment_id)
              REFERENCES geo_core.infra_sim_experiments (tenant_id, project_id, experiment_id),
            CHECK ((pair_id IS NULL)=(pair_side IS NULL))
        );
    """)
    for table in (
        "infra_sim_experiments",
        "infra_sim_experiment_events",
        "infra_sim_assignments",
    ):
        op.execute(f"ALTER TABLE geo_core.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE geo_core.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY infra_project ON geo_core.{table} TO role_prod_app
            USING (tenant_id=nullif(current_setting('geo.tenant_id',true),'')::uuid
               AND project_id=nullif(current_setting('geo.wp11_project_id',true),'')::uuid);
            GRANT SELECT, INSERT ON geo_core.{table} TO role_prod_app;
        """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM geo_core.infra_sim_experiments)
            THEN RAISE EXCEPTION 'Preserve isolated experiment history before downgrade'; END IF;
        END $$;
        DROP TABLE geo_core.infra_sim_assignments, geo_core.infra_sim_experiment_events,
            geo_core.infra_sim_experiments;
    """)
