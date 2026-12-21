CREATE TABLE geo_core.strategy_transition_evidence (
    evidence_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    strategy_id TEXT NOT NULL,
    strategy_version TEXT NOT NULL,
    old_status geo_core.strategy_lifecycle_enum NOT NULL,
    new_status geo_core.strategy_lifecycle_enum NOT NULL,
    evidence_level TEXT NOT NULL CHECK (evidence_level IN ('E0', 'E1', 'E2', 'E3', 'E4')),
    l1_experiment_id UUID REFERENCES geo_core.controlled_experiments(experiment_id),
    l2_experiment_id UUID REFERENCES geo_core.controlled_experiments(experiment_id),
    l3_experiment_id UUID REFERENCES geo_core.controlled_experiments(experiment_id),
    experiment_versions JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(experiment_versions) = 'object'),
    approval_id UUID NOT NULL,
    approver_id TEXT NOT NULL CHECK (length(btrim(approver_id)) > 0),
    approved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    evidence_uri TEXT NOT NULL CHECK (length(btrim(evidence_uri)) > 0),
    confirmed BOOLEAN NOT NULL DEFAULT false,
    independently_replicated BOOLEAN NOT NULL DEFAULT false,
    reverified BOOLEAN NOT NULL DEFAULT false,
    FOREIGN KEY (strategy_id, strategy_version)
        REFERENCES geo_core.geo_strategies(strategy_id, strategy_version),
    CHECK (old_status <> new_status),
    CHECK (NOT confirmed OR (evidence_level IN ('E3', 'E4') AND l3_experiment_id IS NOT NULL)),
    CHECK (NOT independently_replicated OR (evidence_level = 'E4' AND l3_experiment_id IS NOT NULL))
);

-- Only the trusted maintenance connection has access to approved evidence.
REVOKE ALL ON geo_core.strategy_transition_evidence FROM PUBLIC;

CREATE UNIQUE INDEX strategy_transition_evidence_consumed
    ON geo_core.audit_logs ((detail_jsonb->>'evidence_id'))
    WHERE action_type = 'STRATEGY_TRANSITION' AND detail_jsonb->>'outcome' = 'APPLIED';

CREATE FUNCTION geo_core.retain_strategy_transition_audit() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.action_type = 'STRATEGY_TRANSITION' THEN
        RAISE EXCEPTION 'strategy transition audit is append-only' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER retain_strategy_transition_audit
BEFORE UPDATE OR DELETE ON geo_core.audit_logs
FOR EACH ROW EXECUTE FUNCTION geo_core.retain_strategy_transition_audit();

CREATE FUNCTION geo_core.require_strategy_transition_audit() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM geo_core.audit_logs audit
        JOIN geo_core.strategy_transition_evidence evidence
          ON evidence.evidence_id::text = audit.detail_jsonb->>'evidence_id'
        WHERE audit.xmin = pg_current_xact_id()::xid
          AND audit.action_type = 'STRATEGY_TRANSITION'
          AND audit.detail_jsonb->>'outcome' = 'APPLIED'
          AND evidence.strategy_id = OLD.strategy_id
          AND evidence.strategy_version = OLD.strategy_version
          AND evidence.old_status = OLD.lifecycle_status
          AND evidence.new_status = NEW.lifecycle_status
    ) THEN
        RAISE EXCEPTION 'strategy status updates require same-transaction approved evidence and audit'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER require_strategy_transition_audit
BEFORE UPDATE OF lifecycle_status ON geo_core.geo_strategies
FOR EACH ROW WHEN (OLD.lifecycle_status IS DISTINCT FROM NEW.lifecycle_status)
EXECUTE FUNCTION geo_core.require_strategy_transition_audit();
