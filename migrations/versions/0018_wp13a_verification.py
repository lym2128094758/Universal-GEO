"""Bind verification audits to isolated candidate versions and the decision tenant."""

from alembic import op

revision = "0018_wp13a_verification"
down_revision = "0017_wp12b1_work_orders"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE geo_core.wp12_generation_attempts ADD CONSTRAINT wp13_candidate_scope UNIQUE (tenant_id,project_id,candidate_version_id);
        ALTER TABLE geo_core.verification_audits
          ADD COLUMN wp13_candidate_id uuid,
          ADD COLUMN wp13_project_id uuid,
          ADD COLUMN wp13_request_key text,
          ADD COLUMN wp13_mode text,
          ADD CONSTRAINT wp13_candidate_fk FOREIGN KEY (tenant_id,wp13_project_id,wp13_candidate_id)
            REFERENCES geo_core.wp12_generation_attempts(tenant_id,project_id,candidate_version_id),
          ADD CONSTRAINT wp13_decision_fk FOREIGN KEY (tenant_id,wp13_project_id,run_id)
            REFERENCES geo_core.generation_runs(tenant_id,wp10_project_id,run_id),
          ADD CONSTRAINT wp13_binding CHECK (
            (wp13_candidate_id IS NULL AND wp13_project_id IS NULL AND wp13_request_key IS NULL AND wp13_mode IS NULL)
            OR (wp13_candidate_id IS NOT NULL AND wp13_project_id IS NOT NULL AND wp13_request_key IS NOT NULL
                AND wp13_mode IS NOT NULL AND wp13_mode IN ('OFFLINE_RESEARCH','CONTROLLED_EXPERIMENT','PRODUCTION')
                AND NOT fact_gate_passed AND rerank_margin_delta IS NULL)
          );
        CREATE UNIQUE INDEX wp13_verify_once ON geo_core.verification_audits
          (tenant_id,wp13_project_id,wp13_candidate_id,wp13_request_key) WHERE wp13_candidate_id IS NOT NULL;
        CREATE POLICY wp13_project_scope ON geo_core.verification_audits AS RESTRICTIVE TO role_prod_app
          USING (wp13_project_id=nullif(current_setting('geo.wp11_project_id',true),'')::uuid);
        GRANT SELECT, INSERT ON geo_core.verification_audits TO role_prod_app;
        CREATE TRIGGER wp13_keep_verification BEFORE UPDATE OR DELETE ON geo_core.verification_audits
          FOR EACH ROW WHEN (OLD.wp13_candidate_id IS NOT NULL) EXECUTE FUNCTION geo_core.wp11_keep_history();
        CREATE TRIGGER wp13_keep_audit BEFORE UPDATE OR DELETE ON geo_core.audit_logs
          FOR EACH ROW WHEN (OLD.action_type='WP13_VERIFICATION') EXECUTE FUNCTION geo_core.wp11_keep_history();
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM geo_core.verification_audits WHERE wp13_candidate_id IS NOT NULL)
          THEN RAISE EXCEPTION 'Preserve WP13 verification history before downgrade'; END IF;
        END $$;
        DROP TRIGGER wp13_keep_audit ON geo_core.audit_logs;
        DROP TRIGGER wp13_keep_verification ON geo_core.verification_audits;
        REVOKE SELECT, INSERT ON geo_core.verification_audits FROM role_prod_app;
        DROP POLICY wp13_project_scope ON geo_core.verification_audits;
        DROP INDEX geo_core.wp13_verify_once;
        ALTER TABLE geo_core.verification_audits DROP CONSTRAINT wp13_binding, DROP CONSTRAINT wp13_decision_fk,
          DROP CONSTRAINT wp13_candidate_fk, DROP COLUMN wp13_candidate_id, DROP COLUMN wp13_project_id,
          DROP COLUMN wp13_request_key, DROP COLUMN wp13_mode;
        ALTER TABLE geo_core.wp12_generation_attempts
          DROP CONSTRAINT wp13_candidate_scope;
    """)
