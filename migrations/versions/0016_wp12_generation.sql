CREATE TABLE geo_core.wp12_generation_attempts (
    generation_id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    decision_id uuid NOT NULL,
    plan_id uuid NOT NULL,
    plan_hash text NOT NULL CHECK(plan_hash ~ '^[0-9a-f]{64}$'),
    source_article_id uuid NOT NULL,
    source_version_id uuid NOT NULL,
    candidate_version_id uuid,
    request_key text NOT NULL CHECK(length(request_key) BETWEEN 1 AND 200),
    status text NOT NULL CHECK(status IN ('SUCCEEDED','NO_OP','FAILED')),
    receipt jsonb NOT NULL CHECK(jsonb_typeof(receipt)='object'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (tenant_id,project_id,decision_id,request_key),
    UNIQUE (candidate_version_id),
    FOREIGN KEY (tenant_id,project_id,decision_id,plan_id)
      REFERENCES geo_core.optimization_plans(tenant_id,project_id,run_id,plan_id),
    FOREIGN KEY (tenant_id,source_article_id,source_version_id)
      REFERENCES geo_core.article_versions(tenant_id,source_article_id,version_id),
    FOREIGN KEY (tenant_id,source_article_id,candidate_version_id)
      REFERENCES geo_core.article_versions(tenant_id,source_article_id,version_id),
    CHECK ((status='SUCCEEDED')=(candidate_version_id IS NOT NULL))
);
CREATE UNIQUE INDEX wp12_generation_single_success ON geo_core.wp12_generation_attempts(plan_id)
  WHERE status IN ('SUCCEEDED','NO_OP');

ALTER TABLE geo_core.wp12_generation_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE geo_core.wp12_generation_attempts FORCE ROW LEVEL SECURITY;
CREATE POLICY wp12_attempt_scope ON geo_core.wp12_generation_attempts TO role_prod_app
  USING (tenant_id=nullif(current_setting('geo.tenant_id',true),'')::uuid
     AND project_id=nullif(current_setting('geo.wp11_project_id',true),'')::uuid);
GRANT SELECT,INSERT ON geo_core.wp12_generation_attempts TO role_prod_app;
CREATE TRIGGER wp12_keep_generation BEFORE UPDATE OR DELETE ON geo_core.wp12_generation_attempts
  FOR EACH ROW EXECUTE FUNCTION geo_core.wp11_keep_history();
CREATE TRIGGER wp12_keep_generation_audit BEFORE UPDATE OR DELETE ON geo_core.audit_logs
  FOR EACH ROW WHEN (OLD.action_type='WP12_GENERATION')
  EXECUTE FUNCTION geo_core.wp11_keep_history();
