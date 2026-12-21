ALTER TABLE geo_core.tenants ADD COLUMN allow_external_llm BOOLEAN NOT NULL DEFAULT false;

CREATE TABLE geo_core.llm_prices (
    model_id TEXT NOT NULL REFERENCES geo_core.llm_models(llm_model_id),
    price_version TEXT NOT NULL,
    cached_per_million NUMERIC(20,8) NOT NULL CHECK (cached_per_million >= 0),
    input_per_million NUMERIC(20,8) NOT NULL CHECK (input_per_million >= 0),
    output_per_million NUMERIC(20,8) NOT NULL CHECK (output_per_million >= 0),
    effective_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ,
    is_test BOOLEAN NOT NULL DEFAULT false,
    PRIMARY KEY (model_id, price_version),
    CHECK (expires_at IS NULL OR expires_at > effective_at)
);

CREATE TABLE geo_core.llm_budget_limits (
    tenant_id UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    is_mock BOOLEAN NOT NULL,
    daily_cny NUMERIC(24,12) NOT NULL CHECK (daily_cny > 0),
    monthly_cny NUMERIC(24,12) NOT NULL CHECK (monthly_cny > 0),
    task_cny NUMERIC(24,12) NOT NULL CHECK (task_cny > 0),
    PRIMARY KEY (tenant_id, is_mock)
);

CREATE TABLE geo_core.llm_external_grants (
    tenant_id UUID NOT NULL,
    project_id UUID NOT NULL,
    provider TEXT NOT NULL,
    request_sha256 TEXT NOT NULL CHECK (request_sha256 ~ '^[a-f0-9]{64}$'),
    material_ids UUID[] NOT NULL,
    reviewed_by TEXT NOT NULL CHECK (length(btrim(reviewed_by)) > 0),
    redacted BOOLEAN NOT NULL CHECK (redacted),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, project_id, provider, request_sha256),
    FOREIGN KEY (tenant_id,project_id) REFERENCES geo_core.content_portfolios(tenant_id,portfolio_id)
);

CREATE TABLE geo_core.cost_ledger (
    call_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    project_id UUID NOT NULL,
    trace_id UUID NOT NULL,
    generation_run_id UUID REFERENCES geo_core.generation_runs(run_id),
    task_type TEXT NOT NULL,
    provider TEXT NOT NULL,
    requested_model TEXT NOT NULL,
    returned_model TEXT,
    model_snapshot_id TEXT,
    provider_request_id TEXT,
    model_config_version TEXT NOT NULL,
    prompt_template_version TEXT NOT NULL,
    schema_version TEXT,
    allows_distillation BOOLEAN NOT NULL DEFAULT false,
    is_mock BOOLEAN NOT NULL,
    price_model_id TEXT,
    price_version TEXT,
    reserved_cny NUMERIC(24,12) NOT NULL CHECK (reserved_cny >= 0),
    charged_cny NUMERIC(24,12) CHECK (charged_cny >= 0),
    status TEXT NOT NULL CHECK (status IN ('reserved','settled','released','pending')),
    outcome TEXT,
    usage_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    settled_at TIMESTAMPTZ,
    FOREIGN KEY (tenant_id,project_id) REFERENCES geo_core.content_portfolios(tenant_id,portfolio_id),
    FOREIGN KEY (price_model_id,price_version) REFERENCES geo_core.llm_prices(model_id,price_version),
    CHECK ((status IN ('settled','released')) = (charged_cny IS NOT NULL))
);
CREATE INDEX wp07_cost_tenant_window ON geo_core.cost_ledger(tenant_id,is_mock,created_at);
CREATE INDEX wp07_cost_trace ON geo_core.cost_ledger(tenant_id,trace_id,is_mock);

DO $$ DECLARE relation text;
BEGIN
    FOREACH relation IN ARRAY ARRAY['llm_budget_limits','llm_external_grants','cost_ledger']
    LOOP
      EXECUTE format('ALTER TABLE geo_core.%I ENABLE ROW LEVEL SECURITY',relation);
      EXECUTE format('ALTER TABLE geo_core.%I FORCE ROW LEVEL SECURITY',relation);
      EXECUTE format('CREATE POLICY tenant_isolation ON geo_core.%I TO role_prod_app USING '
        '(tenant_id=NULLIF(current_setting(''geo.tenant_id'',true),'''')::uuid)',relation);
    END LOOP;
END $$;

GRANT SELECT ON geo_core.llm_models, geo_core.llm_prices, geo_core.llm_budget_limits,
    geo_core.llm_external_grants, geo_core.cost_ledger, geo_core.generation_runs, geo_core.tenants TO role_prod_app;
GRANT INSERT ON geo_core.cost_ledger TO role_prod_app;
GRANT UPDATE (returned_model,model_snapshot_id,provider_request_id,charged_cny,status,outcome,usage_json,settled_at)
    ON geo_core.cost_ledger TO role_prod_app;
