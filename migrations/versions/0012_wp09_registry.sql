ALTER TABLE geo_core.geo_strategies ADD COLUMN catalog_revision TEXT, ADD COLUMN catalog_metadata JSONB;
ALTER TABLE geo_core.geo_strategies ADD CONSTRAINT wp09_strategy_catalog_shape CHECK (
    (catalog_revision IS NULL AND catalog_metadata IS NULL) OR
    (catalog_revision IS NOT NULL AND catalog_metadata IS NOT NULL
      AND jsonb_typeof(catalog_metadata) = 'object' AND dsl_payload->>'strategy_id'=strategy_id
      AND dsl_payload->>'version'=strategy_version)
);

ALTER TABLE geo_core.strategy_graph_edges
    ADD COLUMN src_version TEXT, ADD COLUMN dst_version TEXT, ADD COLUMN catalog_revision TEXT,
    ADD COLUMN relation_condition JSONB,
    ADD FOREIGN KEY (src_strategy_id,src_version) REFERENCES geo_core.geo_strategies(strategy_id,strategy_version),
    ADD FOREIGN KEY (dst_strategy_id,dst_version) REFERENCES geo_core.geo_strategies(strategy_id,strategy_version),
    ADD CHECK (catalog_revision IS NULL OR (
        src_version IS NOT NULL AND dst_version IS NOT NULL AND src_strategy_id <> dst_strategy_id
        AND interaction_weight = 0
    ));
ALTER TABLE geo_core.strategy_graph_edges DROP CONSTRAINT strategy_graph_edges_edge_type_check;
ALTER TABLE geo_core.strategy_graph_edges ADD CONSTRAINT strategy_graph_edges_edge_type_check CHECK (
    edge_type IN ('CONFLICTS_WITH','PRECEDES','SYNERGIZES_WITH') OR
    (catalog_revision IS NOT NULL AND edge_type IN ('REQUIRES','SOFT_CONFLICT'))
);
CREATE UNIQUE INDEX wp09_relation_identity
  ON geo_core.strategy_graph_edges(catalog_revision,src_strategy_id,src_version,dst_strategy_id,dst_version,edge_type)
  WHERE catalog_revision IS NOT NULL;

CREATE TABLE geo_core.strategy_operations (
  operation_id TEXT NOT NULL CHECK (operation_id ~ '^OP_(0[1-9]|1[0-8])[A-E]$'),
  operation_version TEXT NOT NULL,
  parent_strategy_id TEXT NOT NULL,
  parent_strategy_version TEXT NOT NULL,
  definition JSONB NOT NULL CHECK (jsonb_typeof(definition)='object'),
  PRIMARY KEY (operation_id,operation_version,parent_strategy_version),
  FOREIGN KEY (parent_strategy_id,parent_strategy_version)
    REFERENCES geo_core.geo_strategies(strategy_id,strategy_version),
  CHECK (parent_strategy_id='STR_CORE_00' || substring(operation_id FROM 4 FOR 2)),
  CHECK (definition->>'operation_id'=operation_id AND definition->>'operation_version'=operation_version
     AND definition->>'parent_strategy_id'=parent_strategy_id)
);

CREATE TABLE geo_core.strategy_research_evidence (
  strategy_id TEXT NOT NULL, strategy_version TEXT NOT NULL, source_id TEXT NOT NULL,
  research_record JSONB NOT NULL CHECK (jsonb_typeof(research_record)='object'),
  PRIMARY KEY (strategy_id,strategy_version,source_id),
  FOREIGN KEY (strategy_id,strategy_version) REFERENCES geo_core.geo_strategies(strategy_id,strategy_version),
  CHECK (research_record->'project_effect_verified' = 'false'::jsonb
     AND research_record->'project_evidence_level' = 'null'::jsonb)
);

CREATE TABLE geo_core.strategy_use_policies (
  tenant_id UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
  strategy_id TEXT NOT NULL, strategy_version TEXT NOT NULL,
  platform_id TEXT NOT NULL REFERENCES geo_core.ai_platforms(platform_id),
  policy_version INTEGER NOT NULL CHECK (policy_version > 0),
  valid_from TIMESTAMPTZ NOT NULL, valid_until TIMESTAMPTZ NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  last_verified_at TIMESTAMPTZ, next_review_at TIMESTAMPTZ,
  evidence_window_seconds INTEGER CHECK (evidence_window_seconds > 0),
  model_version_scope TEXT[] NOT NULL DEFAULT '{}',
  review_required BOOLEAN NOT NULL DEFAULT false,
  suspension_reason TEXT CHECK (suspension_reason IN (
    'INSUFFICIENT_EVIDENCE','PLATFORM_MODEL_CHANGED','EFFECT_DECAY','PROVEN_HARM',
    'CONSENT_REVOKED','EMERGENCY_SUSPENSION'
  )),
  source_reference TEXT NOT NULL CHECK (length(btrim(source_reference)) > 0),
  PRIMARY KEY (tenant_id,strategy_id,strategy_version,platform_id,policy_version),
  FOREIGN KEY (strategy_id,strategy_version) REFERENCES geo_core.geo_strategies(strategy_id,strategy_version),
  CHECK (valid_from < valid_until AND (last_verified_at IS NULL OR last_verified_at <= recorded_at))
);
ALTER TABLE geo_core.strategy_use_policies ENABLE ROW LEVEL SECURITY;
ALTER TABLE geo_core.strategy_use_policies FORCE ROW LEVEL SECURITY;
CREATE POLICY wp09_policy_tenant ON geo_core.strategy_use_policies TO role_prod_app
  USING (tenant_id=NULLIF(current_setting('geo.tenant_id',true),'')::uuid);
GRANT SELECT ON geo_core.strategy_use_policies,geo_core.strategy_operations,
  geo_core.strategy_research_evidence,geo_core.strategy_graph_edges TO role_prod_app;

CREATE FUNCTION geo_core.wp09_immutable_definition() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_TABLE_NAME = 'geo_strategies' THEN
    IF OLD.catalog_revision IS NULL THEN
      IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
      RETURN NEW;
    ELSIF TG_OP = 'UPDATE' AND
        ROW(NEW.strategy_id,NEW.strategy_version,NEW.version_num,NEW.strategy_name,NEW.dsl_payload,
            NEW.static_attrs_16,NEW.catalog_revision,NEW.catalog_metadata,NEW.created_at)
        IS NOT DISTINCT FROM
        ROW(OLD.strategy_id,OLD.strategy_version,OLD.version_num,OLD.strategy_name,OLD.dsl_payload,
            OLD.static_attrs_16,OLD.catalog_revision,OLD.catalog_metadata,OLD.created_at)
    THEN RETURN NEW;
    END IF;
  ELSIF TG_TABLE_NAME = 'strategy_graph_edges' AND OLD.catalog_revision IS NULL THEN
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'Versioned strategy definitions, relations, policies and evidence are append-only'
    USING ERRCODE='23514';
END $$;
CREATE TRIGGER wp09_keep_strategy BEFORE UPDATE OR DELETE ON geo_core.geo_strategies
  FOR EACH ROW EXECUTE FUNCTION geo_core.wp09_immutable_definition();
CREATE TRIGGER wp09_keep_edges BEFORE UPDATE OR DELETE ON geo_core.strategy_graph_edges
  FOR EACH ROW EXECUTE FUNCTION geo_core.wp09_immutable_definition();
CREATE TRIGGER wp09_keep_operations BEFORE UPDATE OR DELETE ON geo_core.strategy_operations
  FOR EACH ROW EXECUTE FUNCTION geo_core.wp09_immutable_definition();
CREATE TRIGGER wp09_keep_research BEFORE UPDATE OR DELETE ON geo_core.strategy_research_evidence
  FOR EACH ROW EXECUTE FUNCTION geo_core.wp09_immutable_definition();
CREATE TRIGGER wp09_keep_policies BEFORE UPDATE OR DELETE ON geo_core.strategy_use_policies
  FOR EACH ROW EXECUTE FUNCTION geo_core.wp09_immutable_definition();

-- The scoped view exposes only state/time, never approval identities or audit details.
CREATE VIEW geo_core.strategy_lifecycle_history WITH (security_barrier=true) AS
SELECT a.target_entity AS strategy_id, a.detail_jsonb->>'strategy_version' AS strategy_version,
       a.detail_jsonb->>'new_status' AS lifecycle_status, a.created_at, a.log_id
FROM geo_core.audit_logs a
JOIN geo_core.geo_strategies s ON s.strategy_id=a.target_entity
  AND s.strategy_version=a.detail_jsonb->>'strategy_version' AND s.catalog_revision IS NOT NULL
WHERE a.action_type='STRATEGY_TRANSITION' AND a.detail_jsonb->>'outcome'='APPLIED' AND a.tenant_id IS NULL;
GRANT SELECT ON geo_core.strategy_lifecycle_history TO role_prod_app;

CREATE VIEW geo_core.strategy_project_approvals WITH (security_barrier=true) AS
SELECT e.strategy_id,e.strategy_version,e.approval_id,x.experiment_id,
       x.prereg_config_jsonb->>'platform_id' AS platform_id,
       greatest(e.approved_at,a.created_at,x.created_at) AS available_at
FROM geo_core.strategy_transition_evidence e
JOIN geo_core.controlled_experiments x ON x.experiment_id=e.l3_experiment_id
JOIN geo_core.audit_logs a ON a.detail_jsonb->>'evidence_id'=e.evidence_id::text
WHERE x.tenant_id=NULLIF(current_setting('geo.tenant_id',true),'')::uuid
  AND e.new_status='S8_PRODUCTION' AND e.evidence_level='E4' AND e.independently_replicated
  AND a.action_type='STRATEGY_TRANSITION' AND a.detail_jsonb->>'outcome'='APPLIED'
  AND x.attribution_status='VERIFIED' AND x.preregistration_hash IS NOT NULL
  AND x.prereg_config_jsonb->>'evidence_origin'='project'
  AND x.prereg_config_jsonb->>'experiment_level'='L3'
  AND x.prereg_config_jsonb->>'treatment_strategy_id'=e.strategy_id
  AND x.prereg_config_jsonb->>'treatment_version'=e.strategy_version
  AND x.prereg_config_jsonb->>'experiment_version'=e.experiment_versions->>'L3';
GRANT SELECT ON geo_core.strategy_project_approvals TO role_prod_app;
