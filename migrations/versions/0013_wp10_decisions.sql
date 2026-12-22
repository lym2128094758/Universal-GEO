ALTER TABLE geo_core.generation_runs
    ADD COLUMN wp10_project_id UUID,
    ADD COLUMN wp10_article_version_id UUID,
    ADD COLUMN wp10_feature_snapshot_id UUID,
    ADD COLUMN wp10_snapshot JSONB,
    ADD CONSTRAINT wp10_run_version_fk FOREIGN KEY (tenant_id,source_article_id,wp10_article_version_id)
      REFERENCES geo_core.article_versions(tenant_id,source_article_id,version_id),
    ADD CONSTRAINT wp10_run_project_fk FOREIGN KEY (tenant_id,wp10_project_id)
      REFERENCES geo_core.content_portfolios(tenant_id,portfolio_id),
    ADD CONSTRAINT wp10_run_diagnosis_fk FOREIGN KEY
      (tenant_id,source_article_id,wp10_feature_snapshot_id,wp10_article_version_id)
      REFERENCES geo_core.article_diagnoses(tenant_id,source_article_id,diagnosis_id,article_version_id),
    ADD CHECK (
      (wp10_snapshot IS NULL AND wp10_project_id IS NULL AND wp10_article_version_id IS NULL AND wp10_feature_snapshot_id IS NULL)
      OR (wp10_snapshot IS NOT NULL AND jsonb_typeof(wp10_snapshot)='object' AND wp10_project_id IS NOT NULL AND wp10_article_version_id IS NOT NULL
        AND wp10_feature_snapshot_id IS NOT NULL AND decision_mechanism='deterministic_rule'
        AND exploration_prob IS NULL)
    );

CREATE INDEX wp10_run_lookup ON geo_core.generation_runs(tenant_id,wp10_project_id,decided_at DESC)
  WHERE wp10_snapshot IS NOT NULL;

CREATE FUNCTION geo_core.wp10_keep_run() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.wp10_snapshot IS NOT NULL THEN
    RAISE EXCEPTION 'WP10 decisions are append-only' USING ERRCODE='23514';
  END IF;
  IF TG_OP='DELETE' THEN RETURN OLD; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER wp10_keep_run BEFORE UPDATE OR DELETE ON geo_core.generation_runs
  FOR EACH ROW EXECUTE FUNCTION geo_core.wp10_keep_run();

CREATE FUNCTION geo_core.wp10_keep_decision_audit() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.action_type='WP10_DECISION' THEN
    RAISE EXCEPTION 'WP10 audit records are append-only' USING ERRCODE='23514';
  END IF;
  IF TG_OP='DELETE' THEN RETURN OLD; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER wp10_keep_decision_audit BEFORE UPDATE OR DELETE ON geo_core.audit_logs
  FOR EACH ROW EXECUTE FUNCTION geo_core.wp10_keep_decision_audit();

CREATE TABLE geo_core.decision_experiment_grants (
  tenant_id UUID NOT NULL,
  project_id UUID NOT NULL,
  article_version_id UUID NOT NULL REFERENCES geo_core.article_versions(version_id),
  experiment_id UUID NOT NULL REFERENCES geo_core.controlled_experiments(experiment_id),
  experiment_version TEXT NOT NULL CHECK(length(experiment_version)>0),
  platform_id TEXT NOT NULL REFERENCES geo_core.ai_platforms(platform_id),
  surface_type geo_core.surface_type_enum NOT NULL,
  arm TEXT NOT NULL CHECK(arm IN ('G00','G10','G01','G11')),
  allowed_strategies TEXT[] NOT NULL,
  approved_by TEXT NOT NULL CHECK(length(btrim(approved_by))>0),
  approved_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  expires_at TIMESTAMPTZ NOT NULL CHECK(expires_at>approved_at),
  PRIMARY KEY (tenant_id, project_id,article_version_id,experiment_id,experiment_version),
  FOREIGN KEY (tenant_id,project_id) REFERENCES geo_core.content_portfolios(tenant_id,portfolio_id)
);
ALTER TABLE geo_core.decision_experiment_grants ENABLE ROW LEVEL SECURITY;
ALTER TABLE geo_core.decision_experiment_grants FORCE ROW LEVEL SECURITY;
CREATE POLICY wp10_grant_tenant ON geo_core.decision_experiment_grants FOR SELECT TO role_prod_app
  USING (tenant_id=nullif(current_setting('geo.tenant_id',true),'')::uuid);

-- Bind the exact diagnosis in the ledger without changing the WP08 primary key.
GRANT SELECT ON geo_core.decision_experiment_grants,geo_core.case_library TO role_prod_app;
GRANT SELECT (query_id,query_cluster_id,tenant_id,created_at) ON geo_core.user_queries TO role_prod_app;
GRANT SELECT,INSERT ON geo_core.generation_runs,geo_core.failure_cases TO role_prod_app;

CREATE TABLE geo_core.optimization_decision_requests (
  run_id UUID PRIMARY KEY,
  trace_id UUID NOT NULL,
  tenant_id UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
  project_id UUID NOT NULL,
  article_version_id UUID NOT NULL,
  source_article_id UUID NOT NULL,
  request_jsonb JSONB NOT NULL CHECK(jsonb_typeof(request_jsonb)='object'),
  status TEXT NOT NULL DEFAULT 'QUEUED' CHECK(status IN ('QUEUED','DECIDED','REJECTED')),
  error_code TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  FOREIGN KEY (tenant_id,project_id) REFERENCES geo_core.content_portfolios(tenant_id,portfolio_id),
  FOREIGN KEY (tenant_id,source_article_id,article_version_id)
    REFERENCES geo_core.article_versions(tenant_id,source_article_id,version_id),
  CHECK ((status='REJECTED')=(error_code IS NOT NULL))
);
ALTER TABLE geo_core.optimization_decision_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE geo_core.optimization_decision_requests FORCE ROW LEVEL SECURITY;
CREATE POLICY wp10_request_tenant ON geo_core.optimization_decision_requests TO role_prod_app
  USING (tenant_id=nullif(current_setting('geo.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT ON geo_core.optimization_decision_requests TO role_prod_app;
GRANT UPDATE (status,error_code) ON geo_core.optimization_decision_requests TO role_prod_app;
