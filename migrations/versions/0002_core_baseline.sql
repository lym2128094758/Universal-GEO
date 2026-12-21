CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TYPE geo_core.surface_type_enum AS ENUM (
    'consumer_app',
    'consumer_web',
    'official_web_api',
    'search_api',
    'local_rag'
);

CREATE TYPE geo_core.decision_mechanism_enum AS ENUM (
    'deterministic_rule',
    'human_override',
    'randomized_exploration',
    'model_greedy'
);

CREATE TABLE geo_core.embedding_spaces (
    embedding_space_id     TEXT PRIMARY KEY,
    model_name             TEXT NOT NULL,
    dimensions             INTEGER NOT NULL,
    is_active_serving      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.content_chunks (
    chunk_id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID,
    version_id             UUID REFERENCES geo_core.article_versions(version_id),
    corpus_zone            TEXT NOT NULL CHECK (corpus_zone IN ('fact','case','external','research')),
    chunk_index            INTEGER NOT NULL,
    heading_breadcrumb     TEXT NOT NULL,
    chunk_text             TEXT NOT NULL,
    token_count            INTEGER NOT NULL,
    chunking_version       TEXT NOT NULL DEFAULT 'v1.0',
    is_active              BOOLEAN NOT NULL DEFAULT TRUE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.chunk_embeddings (
    chunk_id               UUID NOT NULL REFERENCES geo_core.content_chunks(chunk_id),
    embedding_space_id     TEXT NOT NULL REFERENCES geo_core.embedding_spaces(embedding_space_id),
    embedding              HALFVEC(1024) NOT NULL,
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (chunk_id, embedding_space_id)
);

CREATE TABLE geo_core.strategy_graph_edges (
    edge_id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    src_strategy_id        TEXT NOT NULL,
    dst_strategy_id        TEXT NOT NULL,
    edge_type              TEXT NOT NULL CHECK (edge_type IN ('CONFLICTS_WITH','PRECEDES','SYNERGIZES_WITH')),
    interaction_weight     DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    evidence_source        TEXT NOT NULL,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.generation_runs (
    run_id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trace_id               UUID NOT NULL,
    tenant_id              UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    source_article_id      UUID NOT NULL REFERENCES geo_core.source_articles(source_article_id),
    experiment_id          UUID,
    decision_action        TEXT NOT NULL,
    decision_mechanism     geo_core.decision_mechanism_enum NOT NULL,
    exploration_prob       DOUBLE PRECISION CHECK (exploration_prob IS NULL OR (exploration_prob > 0.0 AND exploration_prob <= 1.0)),
    candidate_set_jsonb    JSONB NOT NULL DEFAULT '[]'::jsonb,
    selected_plan_jsonb    JSONB NOT NULL DEFAULT '{}'::jsonb,
    unselected_strategies  TEXT[] NOT NULL DEFAULT '{}',
    authorized_fact_ids    UUID[] NOT NULL DEFAULT '{}',
    llm_model_snapshot_id  TEXT NOT NULL,
    prompt_template_ver    TEXT NOT NULL,
    token_in               INTEGER NOT NULL DEFAULT 0,
    token_out              INTEGER NOT NULL DEFAULT 0,
    api_cost_cny           NUMERIC(10,4) NOT NULL DEFAULT 0,
    decided_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (
        (decision_mechanism = 'randomized_exploration' AND exploration_prob IS NOT NULL AND exploration_prob > 0.0)
        OR (
            decision_mechanism IN ('deterministic_rule', 'model_greedy')
            AND (exploration_prob IS NULL OR exploration_prob = 1.0)
        )
        OR (decision_mechanism = 'human_override' AND exploration_prob IS NULL)
    )
);

CREATE TABLE geo_core.ai_responses (
    response_id            UUID NOT NULL DEFAULT gen_random_uuid(),
    job_id                 UUID NOT NULL,
    query_id               UUID NOT NULL,
    platform_id            TEXT NOT NULL,
    surface_type           geo_core.surface_type_enum NOT NULL,
    repeat_run_index       INTEGER NOT NULL,
    is_canary_query        BOOLEAN NOT NULL DEFAULT FALSE,
    platform_model_ver     TEXT,
    probe_env_jsonb        JSONB NOT NULL DEFAULT '{}'::jsonb,
    raw_response_uri       TEXT NOT NULL,
    collection_method      TEXT NOT NULL,
    captured_at            TIMESTAMPTZ NOT NULL,
    available_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (response_id, captured_at)
) PARTITION BY RANGE (captured_at);

CREATE TABLE geo_core.async_jobs (
    job_id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_type               TEXT NOT NULL,
    idempotency_key        TEXT NOT NULL UNIQUE,
    payload_jsonb          JSONB NOT NULL,
    status                 TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','RUNNING','SUCCEEDED','FAILED','DEAD_LETTER')),
    attempts               INTEGER NOT NULL DEFAULT 0,
    run_after              TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.audit_logs (
    log_id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trace_id               UUID NOT NULL,
    tenant_id              UUID,
    actor_id               TEXT NOT NULL,
    action_type            TEXT NOT NULL,
    target_entity          TEXT NOT NULL,
    detail_jsonb           JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.industries (
    industry_id            TEXT PRIMARY KEY,
    industry_name          TEXT NOT NULL,
    compliance_level       TEXT NOT NULL DEFAULT 'standard',
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.brands (
    brand_id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    industry_id            TEXT REFERENCES geo_core.industries(industry_id),
    brand_name             TEXT NOT NULL,
    aliases                TEXT[] NOT NULL DEFAULT '{}',
    is_competitor          BOOLEAN NOT NULL DEFAULT FALSE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.products_services (
    product_id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    brand_id               UUID NOT NULL REFERENCES geo_core.brands(brand_id),
    product_name           TEXT NOT NULL,
    spec_schema_jsonb      JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.external_sources (
    external_source_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    industry_id            TEXT REFERENCES geo_core.industries(industry_id),
    url                    TEXT NOT NULL UNIQUE,
    domain_host            TEXT NOT NULL,
    source_tier            CHAR(1) NOT NULL CHECK (source_tier IN ('A','B','C','D')),
    truthfinder_score      DOUBLE PRECISION NOT NULL DEFAULT 0.5,
    etag                   TEXT,
    self_origin_flag       BOOLEAN NOT NULL DEFAULT FALSE,
    exclude_from_fact_rag  BOOLEAN NOT NULL DEFAULT FALSE,
    raw_snapshot_uri       TEXT,
    last_crawled_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.query_clusters (
    query_cluster_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID REFERENCES geo_core.tenants(tenant_id),
    industry_id            TEXT REFERENCES geo_core.industries(industry_id),
    cluster_name           TEXT NOT NULL,
    intent_type            TEXT NOT NULL CHECK (intent_type IN ('definition','comparison','howto','troubleshooting','review')),
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.user_queries (
    query_id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    query_cluster_id       UUID NOT NULL REFERENCES geo_core.query_clusters(query_cluster_id),
    tenant_id              UUID REFERENCES geo_core.tenants(tenant_id),
    raw_user_query         TEXT NOT NULL,
    query_variants_jsonb   JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_branded_query       BOOLEAN NOT NULL DEFAULT FALSE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.ai_platforms (
    platform_id            TEXT PRIMARY KEY,
    platform_name          TEXT NOT NULL,
    region_code            TEXT NOT NULL DEFAULT 'CN',
    crawler_user_agents    TEXT[] NOT NULL DEFAULT '{}',
    has_official_api       BOOLEAN NOT NULL DEFAULT FALSE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.publish_channels (
    channel_id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    channel_type           TEXT NOT NULL CHECK (channel_type IN ('official_web','zhihu','wechat_mp','douyin','baijiahao','media','other')),
    domain_host            TEXT NOT NULL,
    authority_snapshot     DOUBLE PRECISION,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.llm_models (
    llm_model_id           TEXT PRIMARY KEY,
    provider_name          TEXT NOT NULL,
    snapshot_version       TEXT NOT NULL,
    input_price_per_1m     NUMERIC(10,4) NOT NULL DEFAULT 0,
    output_price_per_1m    NUMERIC(10,4) NOT NULL DEFAULT 0,
    allows_distillation    BOOLEAN NOT NULL DEFAULT FALSE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.prompt_templates (
    prompt_template_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_name          TEXT NOT NULL,
    version_tag            TEXT NOT NULL,
    fixed_core_anchor_c    TEXT NOT NULL,
    adaptive_delta_a       TEXT NOT NULL DEFAULT '',
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (template_name, version_tag)
);

CREATE TABLE geo_core.article_diagnoses (
    diagnosis_id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    source_article_id      UUID NOT NULL REFERENCES geo_core.source_articles(source_article_id),
    ax_score               DOUBLE PRECISION,
    fragmentation_score    DOUBLE PRECISION,
    recoverability_score   DOUBLE PRECISION,
    competitor_gap_jsonb   JSONB NOT NULL DEFAULT '{}'::jsonb,
    diagnosed_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.verification_audits (
    audit_id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id                 UUID NOT NULL REFERENCES geo_core.generation_runs(run_id),
    tenant_id              UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    fact_gate_passed       BOOLEAN NOT NULL,
    cascade_conflicts_cnt  INTEGER NOT NULL DEFAULT 0,
    rerank_margin_delta    DOUBLE PRECISION,
    vcr_suspicion_score    DOUBLE PRECISION,
    human_reviewer_id      TEXT,
    audit_detail_jsonb     JSONB NOT NULL DEFAULT '{}'::jsonb,
    audited_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.published_pages (
    page_id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    version_id             UUID NOT NULL REFERENCES geo_core.article_versions(version_id),
    channel_id             UUID NOT NULL REFERENCES geo_core.publish_channels(channel_id),
    live_url               TEXT NOT NULL,
    canonical_url          TEXT,
    published_at           TIMESTAMPTZ NOT NULL,
    post_publish_sha256    TEXT,
    cms_modified_flag      BOOLEAN NOT NULL DEFAULT FALSE,
    render_status          TEXT NOT NULL DEFAULT 'UNKNOWN',
    crawled_at             TIMESTAMPTZ,
    UNIQUE (live_url, published_at)
);

CREATE TABLE geo_core.monitoring_jobs (
    job_id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID REFERENCES geo_core.tenants(tenant_id),
    platform_id            TEXT NOT NULL REFERENCES geo_core.ai_platforms(platform_id),
    surface_type           geo_core.surface_type_enum NOT NULL,
    schedule_cron          TEXT NOT NULL,
    repeat_runs_r          INTEGER NOT NULL DEFAULT 10,
    is_canary_job          BOOLEAN NOT NULL DEFAULT FALSE,
    is_active              BOOLEAN NOT NULL DEFAULT TRUE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.response_citations (
    citation_id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    response_id            UUID NOT NULL,
    response_captured_at   TIMESTAMPTZ NOT NULL,
    matched_page_id        UUID REFERENCES geo_core.published_pages(page_id),
    matched_brand_id       UUID REFERENCES geo_core.brands(brand_id),
    cited_url              TEXT,
    cited_domain           TEXT,
    citation_rank          INTEGER,
    mention_rank           INTEGER,
    is_inline_cited        BOOLEAN NOT NULL DEFAULT FALSE,
    linkage_type           TEXT NOT NULL CHECK (linkage_type IN ('exact_url','canonical_url','repost_fp','claim_absorption','unlinked')),
    linkage_confidence     DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    FOREIGN KEY (response_id, response_captured_at) REFERENCES geo_core.ai_responses(response_id, captured_at)
);

CREATE TABLE geo_core.performance_metrics (
    metric_id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    experiment_id          UUID REFERENCES geo_core.controlled_experiments(experiment_id),
    page_id                UUID REFERENCES geo_core.published_pages(page_id),
    platform_id            TEXT NOT NULL REFERENCES geo_core.ai_platforms(platform_id),
    surface_type           geo_core.surface_type_enum NOT NULL,
    metrics_12_jsonb       JSONB NOT NULL,
    cuped_covariate_jsonb  JSONB NOT NULL DEFAULT '{}'::jsonb,
    window_days            INTEGER NOT NULL DEFAULT 14,
    computed_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.failure_cases (
    failure_id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID REFERENCES geo_core.tenants(tenant_id),
    run_id                 UUID REFERENCES geo_core.generation_runs(run_id),
    experiment_id          UUID REFERENCES geo_core.controlled_experiments(experiment_id),
    strategy_id            TEXT,
    failure_taxonomy       TEXT NOT NULL,
    is_negative_tombstone  BOOLEAN NOT NULL DEFAULT FALSE,
    root_cause_jsonb       JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.case_library (
    case_id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              UUID REFERENCES geo_core.tenants(tenant_id),
    run_id                 UUID REFERENCES geo_core.generation_runs(run_id),
    experiment_id          UUID REFERENCES geo_core.controlled_experiments(experiment_id),
    abstracted_pattern     TEXT NOT NULL,
    structured_diff_jsonb  JSONB NOT NULL,
    measured_lift          DOUBLE PRECISION,
    anonymization_verified BOOLEAN NOT NULL DEFAULT FALSE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.lineage_edges (
    edge_id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    src_entity_type        TEXT NOT NULL,
    src_entity_id          UUID NOT NULL,
    dst_entity_type        TEXT NOT NULL,
    dst_entity_id          UUID NOT NULL,
    relation_type          TEXT NOT NULL,
    code_git_sha           TEXT,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.propagation_edges (
    prop_edge_id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    src_page_id            UUID NOT NULL REFERENCES geo_core.published_pages(page_id),
    dst_external_source_id UUID NOT NULL REFERENCES geo_core.external_sources(external_source_id),
    root_family_id         UUID NOT NULL,
    match_layer            TEXT NOT NULL,
    similarity_score       DOUBLE PRECISION NOT NULL,
    detected_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.feature_registry (
    feature_id             TEXT PRIMARY KEY,
    manifest_version       TEXT NOT NULL,
    feature_group          TEXT NOT NULL CHECK (feature_group IN ('x_art','x_str','x_sem','e_dir','e_ctx','dynamic_plugin')),
    direction_sign         SMALLINT NOT NULL DEFAULT 0 CHECK (direction_sign IN (-1, 0, 1)),
    code_git_sha           TEXT NOT NULL,
    status                 TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('SHADOW_BACKFILL','ACTIVE','DEPRECATED')),
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.feature_values (
    feature_val_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    feature_id             TEXT NOT NULL REFERENCES geo_core.feature_registry(feature_id),
    source_article_id      UUID NOT NULL REFERENCES geo_core.source_articles(source_article_id),
    root_family_id         UUID NOT NULL,
    feature_version        TEXT NOT NULL,
    numeric_value          DOUBLE PRECISION,
    as_of_ts               TIMESTAMPTZ NOT NULL,
    computed_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (feature_id, source_article_id, feature_version, as_of_ts)
);

CREATE TABLE geo_core.training_datasets (
    dataset_id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_type              TEXT NOT NULL,
    label_tier             TEXT NOT NULL CHECK (label_tier IN ('T1','T2','T3')),
    split_key              TEXT NOT NULL DEFAULT 'root_family_id',
    parquet_uri            TEXT NOT NULL,
    dvc_commit_hash        TEXT NOT NULL,
    revoked_dirty          BOOLEAN NOT NULL DEFAULT FALSE,
    frozen_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE geo_core.model_registry (
    model_version_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_family           TEXT NOT NULL CHECK (model_family IN ('scheme0_rule','scheme1_lgbm','scheme3_plus_lora')),
    dataset_id             UUID REFERENCES geo_core.training_datasets(dataset_id),
    feature_manifest_ver   TEXT NOT NULL,
    code_git_sha           TEXT NOT NULL,
    weights_uri            TEXT NOT NULL,
    eval_card_jsonb        JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_active_prod         BOOLEAN NOT NULL DEFAULT FALSE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- The parent is a baseline logical table. A default partition holds observations
-- until a dedicated monthly partition is provisioned.
CREATE TABLE geo_core.ai_responses_default PARTITION OF geo_core.ai_responses DEFAULT;

DO $$
DECLARE
    relation text;
    role_name text;
BEGIN
    FOREACH relation IN ARRAY ARRAY[
        'content_chunks', 'generation_runs', 'audit_logs', 'brands', 'products_services',
        'query_clusters', 'user_queries', 'publish_channels', 'article_diagnoses', 'verification_audits',
        'published_pages', 'monitoring_jobs', 'failure_cases', 'case_library'
    ] LOOP
        EXECUTE format('ALTER TABLE geo_core.%I ENABLE ROW LEVEL SECURITY', relation);
        EXECUTE format('ALTER TABLE geo_core.%I FORCE ROW LEVEL SECURITY', relation);
        EXECUTE format(
            'CREATE POLICY tenant_isolation ON geo_core.%I USING (tenant_id = '
            'NULLIF(current_setting(''geo.tenant_id'', true), '''')::uuid)',
            relation
        );
    END LOOP;

    FOREACH role_name IN ARRAY ARRAY['role_prod_app', 'role_trainer_ro', 'role_discovery_ro']
    LOOP
        BEGIN
            EXECUTE format(
                'CREATE ROLE %I NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS',
                role_name
            );
        EXCEPTION WHEN duplicate_object OR unique_violation THEN
            NULL;
        END;
        IF EXISTS (
            SELECT 1 FROM pg_roles WHERE rolname = role_name AND
                (rolcanlogin OR rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication)
        ) THEN
            RAISE EXCEPTION 'Existing role % violates the GEO privilege boundary', role_name;
        END IF;
    END LOOP;
END;
$$;

GRANT USAGE ON SCHEMA geo_core TO role_prod_app, role_trainer_ro, role_discovery_ro;
GRANT USAGE, CREATE ON SCHEMA geo_discovery TO role_discovery_ro;

GRANT SELECT ON geo_core.industries, geo_core.ai_platforms, geo_core.embedding_spaces
    TO role_prod_app, role_trainer_ro, role_discovery_ro;
GRANT SELECT ON geo_core.geo_strategies, geo_core.factual_claims, geo_core.client_materials
    TO role_prod_app;
GRANT SELECT, INSERT ON geo_core.content_portfolios, geo_core.source_articles,
    geo_core.article_versions, geo_core.controlled_experiments TO role_prod_app;
GRANT UPDATE (portfolio_name, domain) ON geo_core.content_portfolios TO role_prod_app;

INSERT INTO geo_core.industries (industry_id, industry_name)
VALUES ('education', '教育');
INSERT INTO geo_core.ai_platforms (platform_id, platform_name)
VALUES ('deepseek', 'DeepSeek');
