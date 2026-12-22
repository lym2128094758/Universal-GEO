"""Persist synthetic execution results without writing official feedback."""

from alembic import op

revision = "0021_infra_sim_observations"
down_revision = "0020_infra_sim_experiments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE geo_core.infra_sim_observations (
            tenant_id uuid NOT NULL, project_id uuid NOT NULL, experiment_id uuid NOT NULL,
            family_id uuid NOT NULL, query_family uuid NOT NULL, repeat_index integer NOT NULL CHECK (repeat_index>=0),
            payload jsonb NOT NULL CHECK (payload->>'source' IS NOT DISTINCT FROM 'SIMULATED'),
            recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (tenant_id,project_id,experiment_id,family_id,query_family,repeat_index),
            FOREIGN KEY (tenant_id,project_id,experiment_id,family_id)
              REFERENCES geo_core.infra_sim_assignments(tenant_id,project_id,experiment_id,family_id)
        );
        CREATE TABLE geo_core.infra_sim_analysis (
            tenant_id uuid NOT NULL, project_id uuid NOT NULL, experiment_id uuid NOT NULL,
            preregistration_hash text NOT NULL CHECK (preregistration_hash ~ '^[a-f0-9]{64}$'),
            summary jsonb NOT NULL CHECK (summary->>'source' IS NOT DISTINCT FROM 'SIMULATED'),
            recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (tenant_id,project_id,experiment_id),
            FOREIGN KEY (tenant_id,project_id,experiment_id)
              REFERENCES geo_core.infra_sim_experiments(tenant_id,project_id,experiment_id)
        );
        CREATE TABLE geo_core.infra_sim_holds (
            tenant_id uuid NOT NULL, project_id uuid NOT NULL, experiment_id uuid NOT NULL,
            hold_id uuid NOT NULL DEFAULT gen_random_uuid(),
            phase text NOT NULL, reason text NOT NULL, observed_at timestamptz NOT NULL,
            PRIMARY KEY(tenant_id,project_id,experiment_id,hold_id),
            FOREIGN KEY (tenant_id,project_id,experiment_id)
              REFERENCES geo_core.infra_sim_experiments(tenant_id,project_id,experiment_id)
        );
    """)
    for table in ("infra_sim_observations", "infra_sim_analysis", "infra_sim_holds"):
        op.execute(f"""
            ALTER TABLE geo_core.{table} ENABLE ROW LEVEL SECURITY;
            ALTER TABLE geo_core.{table} FORCE ROW LEVEL SECURITY;
            CREATE POLICY infra_project ON geo_core.{table} TO role_prod_app
            USING (tenant_id=nullif(current_setting('geo.tenant_id',true),'')::uuid
               AND project_id=nullif(current_setting('geo.wp11_project_id',true),'')::uuid);
            GRANT SELECT, INSERT ON geo_core.{table} TO role_prod_app;
        """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM geo_core.infra_sim_observations)
               OR EXISTS (SELECT 1 FROM geo_core.infra_sim_analysis)
               OR EXISTS (SELECT 1 FROM geo_core.infra_sim_holds)
            THEN RAISE EXCEPTION 'Preserve isolated observation history before downgrade'; END IF;
        END $$;
        DROP TABLE geo_core.infra_sim_observations, geo_core.infra_sim_analysis, geo_core.infra_sim_holds;
    """)
