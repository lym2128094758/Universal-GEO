ALTER TABLE geo_core.generation_runs ADD CONSTRAINT wp11_run_identity
    UNIQUE (tenant_id, wp10_project_id, run_id);

CREATE TABLE geo_core.optimization_plans (
    plan_id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    run_id uuid NOT NULL,
    revision integer NOT NULL CHECK (revision > 0),
    parent_plan_id uuid,
    plan_sha256 text NOT NULL CHECK (plan_sha256 ~ '^[0-9a-f]{64}$'),
    archive jsonb NOT NULL CHECK (jsonb_typeof(archive) = 'object'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (tenant_id, project_id, run_id, plan_id),
    UNIQUE (tenant_id, project_id, run_id, revision),
    UNIQUE (parent_plan_id),
    FOREIGN KEY (tenant_id, project_id, run_id)
      REFERENCES geo_core.generation_runs(tenant_id, wp10_project_id, run_id),
    FOREIGN KEY (tenant_id, project_id, run_id, parent_plan_id)
      REFERENCES geo_core.optimization_plans(tenant_id, project_id, run_id, plan_id),
    CHECK ((revision = 1) = (parent_plan_id IS NULL)),
    CHECK (parent_plan_id IS DISTINCT FROM plan_id),
    CHECK ((archive->'plan'->>'plan_id' = plan_id::text
      AND archive->>'plan_revision' = revision::text
      AND archive->'scope'->>'tenant_id' = tenant_id::text
      AND archive->'scope'->>'project_id' = project_id::text
      AND archive->>'decision_id' = run_id::text) IS TRUE)
);

CREATE TABLE geo_core.optimization_plan_reviews (
    review_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id uuid NOT NULL,
    project_id uuid NOT NULL,
    run_id uuid NOT NULL,
    plan_id uuid NOT NULL UNIQUE,
    resulting_plan_id uuid,
    action text NOT NULL CHECK (action IN ('APPROVE','REJECT','OVERRIDE')),
    actor_id text NOT NULL CHECK (length(btrim(actor_id)) BETWEEN 1 AND 200),
    approval_identity text NOT NULL CHECK (approval_identity = 'PROJECT_PLAN_REVIEWER'),
    reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 1 AND 2000),
    changed_fields text[] NOT NULL,
    trace_id uuid NOT NULL,
    decision_mechanism geo_core.decision_mechanism_enum,
    exploration_prob double precision CHECK (exploration_prob IS NULL),
    reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (tenant_id, project_id, run_id, plan_id)
      REFERENCES geo_core.optimization_plans(tenant_id, project_id, run_id, plan_id),
    FOREIGN KEY (tenant_id, project_id, run_id, resulting_plan_id)
      REFERENCES geo_core.optimization_plans(tenant_id, project_id, run_id, plan_id),
    CHECK (resulting_plan_id IS DISTINCT FROM plan_id),
    CHECK ((action = 'OVERRIDE') = (resulting_plan_id IS NOT NULL)),
    CHECK ((action = 'OVERRIDE' AND decision_mechanism IS NOT DISTINCT FROM 'human_override')
        OR (action <> 'OVERRIDE' AND decision_mechanism IS NULL)),
    CHECK ((action = 'OVERRIDE') = (cardinality(changed_fields) > 0))
);
CREATE INDEX wp11_review_run ON geo_core.optimization_plan_reviews(tenant_id,project_id,run_id,reviewed_at);

ALTER TABLE geo_core.optimization_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE geo_core.optimization_plans FORCE ROW LEVEL SECURITY;
ALTER TABLE geo_core.optimization_plan_reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE geo_core.optimization_plan_reviews FORCE ROW LEVEL SECURITY;

CREATE POLICY wp11_plan_scope ON geo_core.optimization_plans TO role_prod_app
  USING (tenant_id=nullif(current_setting('geo.tenant_id',true),'')::uuid
     AND project_id=nullif(current_setting('geo.wp11_project_id',true),'')::uuid);
CREATE POLICY wp11_review_scope ON geo_core.optimization_plan_reviews TO role_prod_app
  USING (tenant_id=nullif(current_setting('geo.tenant_id',true),'')::uuid
     AND project_id=nullif(current_setting('geo.wp11_project_id',true),'')::uuid);
GRANT SELECT, INSERT ON geo_core.optimization_plans,geo_core.optimization_plan_reviews TO role_prod_app;

CREATE FUNCTION geo_core.wp11_keep_history() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'WP11 records are append-only' USING ERRCODE='23514';
END $$;
CREATE TRIGGER wp11_keep_plan BEFORE UPDATE OR DELETE ON geo_core.optimization_plans
  FOR EACH ROW EXECUTE FUNCTION geo_core.wp11_keep_history();
CREATE TRIGGER wp11_keep_review BEFORE UPDATE OR DELETE ON geo_core.optimization_plan_reviews
  FOR EACH ROW EXECUTE FUNCTION geo_core.wp11_keep_history();
CREATE TRIGGER wp11_keep_audit BEFORE UPDATE OR DELETE ON geo_core.audit_logs
  FOR EACH ROW WHEN (OLD.action_type IN ('WP11_PLAN_BUILT','WP11_PLAN_REVIEW'))
  EXECUTE FUNCTION geo_core.wp11_keep_history();

CREATE FUNCTION geo_core.wp11_keep_revision_link() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_TABLE_NAME='optimization_plans' THEN
    IF NEW.parent_plan_id IS NOT NULL AND NOT EXISTS (
      SELECT 1 FROM geo_core.optimization_plans p WHERE p.plan_id=NEW.parent_plan_id
        AND p.tenant_id=NEW.tenant_id AND p.project_id=NEW.project_id AND p.run_id=NEW.run_id
        AND p.revision+1=NEW.revision
    ) THEN RAISE EXCEPTION 'WP11 parent revision mismatch' USING ERRCODE='23514'; END IF;
  ELSIF NEW.resulting_plan_id IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM geo_core.optimization_plans p WHERE p.plan_id=NEW.resulting_plan_id
      AND p.tenant_id=NEW.tenant_id AND p.project_id=NEW.project_id AND p.run_id=NEW.run_id
      AND p.parent_plan_id=NEW.plan_id
  ) THEN RAISE EXCEPTION 'WP11 override result is not a child' USING ERRCODE='23514'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER wp11_revision_link BEFORE INSERT ON geo_core.optimization_plans
  FOR EACH ROW EXECUTE FUNCTION geo_core.wp11_keep_revision_link();
CREATE TRIGGER wp11_override_link BEFORE INSERT ON geo_core.optimization_plan_reviews
  FOR EACH ROW EXECUTE FUNCTION geo_core.wp11_keep_revision_link();
