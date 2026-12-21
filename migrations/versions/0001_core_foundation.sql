CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE SCHEMA geo_core;

CREATE SCHEMA geo_discovery;

CREATE TYPE geo_core.strategy_lifecycle_enum AS ENUM (
    'S0_LATENT_PATTERN',
    'S1_HYPOTHESIS',
    'S2_CANDIDATE_DSL',
    'S3_NOVELTY_AUDIT',
    'S4_OFFLINE_L1',
    'S5_SIM_RAG_L2',
    'S6_LIVE_RCT_L3',
    'S7_CONDITIONAL_CANARY',
    'S8_PRODUCTION',
    'S9_MONITORING',
    'S10_DECAY_ALERT',
    'S11_REVERIFY_OR_REVISE',
    'S12_RETIRED_NEGATIVE',
    'S13_DORMANT_ARCHIVE'
);

CREATE TABLE geo_core.tenants (
    tenant_id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_name            TEXT NOT NULL,
    isolation_mode         TEXT NOT NULL DEFAULT 'pool_rls' CHECK (isolation_mode IN ('pool_rls','schema_bridge','dedicated_silo')),
    default_allow_training BOOLEAN NOT NULL DEFAULT FALSE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.client_materials (
    material_id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    zone_type              TEXT NOT NULL CHECK (zone_type IN ('fact','opinion','marketing')),
    source_tier            CHAR(1) NOT NULL CHECK (source_tier IN ('A','B','C','D')),
    raw_object_uri         TEXT NOT NULL,
    sha256_hash            TEXT NOT NULL,
    allow_model_training   BOOLEAN NOT NULL DEFAULT FALSE,
    allow_cross_tenant_agg BOOLEAN NOT NULL DEFAULT FALSE,
    consent_revoked_at     TIMESTAMPTZ,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, sha256_hash)
);

CREATE TABLE geo_core.content_portfolios (
    portfolio_id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    domain                 TEXT NOT NULL,
    portfolio_name         TEXT NOT NULL,
    target_query_clusters  UUID[] NOT NULL DEFAULT '{}',
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.source_articles (
    source_article_id      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    portfolio_id           UUID REFERENCES geo_core.content_portfolios(portfolio_id),
    root_family_id         UUID NOT NULL DEFAULT gen_random_uuid(),
    title                  TEXT NOT NULL,
    origin_url             TEXT,
    raw_body_uri           TEXT NOT NULL,
    raw_html_uri           TEXT NOT NULL,
    dom_snapshot_uri       TEXT,
    ax_audit_jsonb         JSONB NOT NULL DEFAULT '{}'::jsonb,
    page_metadata_jsonb    JSONB NOT NULL DEFAULT '{}'::jsonb,
    original_citations     JSONB NOT NULL DEFAULT '[]'::jsonb,
    content_sha256         TEXT NOT NULL,
    original_published_at  TIMESTAMPTZ,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, content_sha256)
);

CREATE TABLE geo_core.article_versions (
    version_id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    source_article_id      UUID NOT NULL REFERENCES geo_core.source_articles(source_article_id),
    parent_version_id      UUID,
    origin_type            TEXT NOT NULL CHECK (origin_type IN ('human_original','system_generated','human_edited')),
    version_num            INTEGER NOT NULL DEFAULT 0,
    content_markdown       TEXT NOT NULL,
    structured_meta        JSONB NOT NULL DEFAULT '{}'::jsonb,
    immutable_block_ids    TEXT[] NOT NULL DEFAULT '{}',
    diff_from_parent       JSONB NOT NULL DEFAULT '{}'::jsonb,
    edit_ratio             DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    ai_label_status        TEXT NOT NULL DEFAULT 'UNLABELED',
    winnowing_hashes       BIGINT[] NOT NULL DEFAULT '{}',
    minhash_sig            BYTEA,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_article_id, version_num)
);

CREATE TABLE geo_core.factual_claims (
    claim_id               UUID NOT NULL DEFAULT gen_random_uuid(),
    tenant_id              UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    source_material_id     UUID NOT NULL,
    source_zone_type       TEXT GENERATED ALWAYS AS ('fact'::text) STORED,
    entity_key             TEXT NOT NULL,
    claim_text             TEXT NOT NULL,
    numeric_payload        JSONB NOT NULL DEFAULT '{}'::jsonb,
    source_tier            CHAR(1) NOT NULL CHECK (source_tier IN ('A','B','C','D')),
    claim_status           TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (claim_status IN ('ACTIVE','SUPERSEDED','DISPUTED','RETRACTED')),
    scope_conditions       JSONB NOT NULL DEFAULT '{}'::jsonb,
    valid_period           TSTZRANGE NOT NULL,
    sys_period             TSTZRANGE NOT NULL DEFAULT tstzrange(now(), 'infinity', '[)'),
    PRIMARY KEY (claim_id, valid_period WITHOUT OVERLAPS),
    CHECK (NOT isempty(valid_period) AND lower_inc(valid_period) AND NOT upper_inc(valid_period))
);

CREATE TABLE geo_core.geo_strategies (
    strategy_id            TEXT NOT NULL,
    version_num            INTEGER NOT NULL DEFAULT 1,
    strategy_version       TEXT NOT NULL CHECK (length(strategy_version) > 0),
    strategy_name          TEXT NOT NULL,
    dsl_payload            JSONB NOT NULL,
    static_attrs_16        JSONB NOT NULL DEFAULT '{}'::jsonb,
    lifecycle_status       geo_core.strategy_lifecycle_enum NOT NULL DEFAULT 'S2_CANDIDATE_DSL',
    eb_alpha               DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    eb_beta                DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (strategy_id, version_num)
);

CREATE TABLE geo_core.controlled_experiments (
    experiment_id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID REFERENCES geo_core.tenants(tenant_id),
    design_type            TEXT NOT NULL CHECK (design_type IN ('matched_pair_rct','cluster_rct','did_quasi','switchback')),
    preregistration_hash   TEXT CHECK (preregistration_hash ~ '^[0-9a-f]{64}$'),
    prereg_config_jsonb    JSONB NOT NULL,
    cluster_unit_key       TEXT NOT NULL,
    sample_size_assumptions JSONB NOT NULL,
    ate_estimate           DOUBLE PRECISION,
    ci_low                 DOUBLE PRECISION,
    ci_high                DOUBLE PRECISION,
    p_value                DOUBLE PRECISION,
    attribution_status     TEXT NOT NULL DEFAULT 'RUNNING' CHECK (attribution_status IN ('RUNNING','VERIFIED','INCONCLUSIVE','CONFOUNDED','ABORTED')),
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE geo_core.client_materials
    ADD UNIQUE (tenant_id, material_id, zone_type, source_tier);

ALTER TABLE geo_core.content_portfolios ADD UNIQUE (tenant_id, portfolio_id);
ALTER TABLE geo_core.source_articles
    ADD UNIQUE (tenant_id, source_article_id),
    ADD FOREIGN KEY (tenant_id, portfolio_id)
        REFERENCES geo_core.content_portfolios (tenant_id, portfolio_id),
    ADD CHECK (content_sha256 ~ '^[0-9a-f]{64}$');

ALTER TABLE geo_core.article_versions
    ADD UNIQUE (tenant_id, source_article_id, version_id),
    ADD FOREIGN KEY (tenant_id, source_article_id)
        REFERENCES geo_core.source_articles (tenant_id, source_article_id),
    ADD FOREIGN KEY (tenant_id, source_article_id, parent_version_id)
        REFERENCES geo_core.article_versions (tenant_id, source_article_id, version_id),
    ADD CHECK (
        (version_num = 0 AND parent_version_id IS NULL AND origin_type = 'human_original')
        OR (version_num > 0 AND parent_version_id IS NOT NULL)
    );

ALTER TABLE geo_core.factual_claims
    ADD FOREIGN KEY (tenant_id, source_material_id, source_zone_type, source_tier)
        REFERENCES geo_core.client_materials (tenant_id, material_id, zone_type, source_tier);

ALTER TABLE geo_core.geo_strategies ADD UNIQUE (strategy_id, strategy_version);

CREATE FUNCTION geo_core.enforce_article_version_chain() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'article versions are append-only' USING ERRCODE = '23514';
    END IF;
    IF NEW.parent_version_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM geo_core.article_versions parent
        WHERE parent.version_id = NEW.parent_version_id
          AND parent.tenant_id = NEW.tenant_id
          AND parent.source_article_id = NEW.source_article_id
          AND parent.version_num < NEW.version_num
    ) THEN
        RAISE EXCEPTION 'parent must be an earlier version of the same article'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER enforce_article_version_chain
BEFORE INSERT OR UPDATE OR DELETE ON geo_core.article_versions
FOR EACH ROW EXECUTE FUNCTION geo_core.enforce_article_version_chain();

CREATE FUNCTION geo_core.freeze_strategy_definition() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'strategy versions are retained' USING ERRCODE = '23514';
    END IF;
    IF ROW(NEW.strategy_id, NEW.version_num, NEW.strategy_version, NEW.strategy_name,
           NEW.dsl_payload, NEW.static_attrs_16, NEW.created_at)
       IS DISTINCT FROM
       ROW(OLD.strategy_id, OLD.version_num, OLD.strategy_version, OLD.strategy_name,
           OLD.dsl_payload, OLD.static_attrs_16, OLD.created_at)
    THEN
        RAISE EXCEPTION 'strategy definition changes require a new version'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER freeze_strategy_definition
BEFORE UPDATE OR DELETE ON geo_core.geo_strategies
FOR EACH ROW EXECUTE FUNCTION geo_core.freeze_strategy_definition();

DO $$
DECLARE
    relation text;
BEGIN
    FOREACH relation IN ARRAY ARRAY[
        'tenants', 'client_materials', 'content_portfolios', 'source_articles',
        'article_versions', 'factual_claims', 'controlled_experiments'
    ] LOOP
        EXECUTE format('ALTER TABLE geo_core.%I ENABLE ROW LEVEL SECURITY', relation);
        EXECUTE format('ALTER TABLE geo_core.%I FORCE ROW LEVEL SECURITY', relation);
        EXECUTE format(
            'CREATE POLICY tenant_isolation ON geo_core.%I USING (tenant_id = '
            'NULLIF(current_setting(''geo.tenant_id'', true), '''')::uuid)',
            relation
        );
    END LOOP;
END;
$$;
