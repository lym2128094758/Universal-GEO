ALTER TABLE geo_core.source_articles
    ADD CONSTRAINT wp06_article_project UNIQUE (tenant_id, portfolio_id, source_article_id);

CREATE TABLE geo_core.knowledge_bases (
    knowledge_base_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    project_id UUID NOT NULL,
    name TEXT NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 200),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, project_id, knowledge_base_id),
    UNIQUE (tenant_id, project_id, name),
    FOREIGN KEY (tenant_id, project_id) REFERENCES geo_core.content_portfolios(tenant_id, portfolio_id)
);

CREATE TABLE geo_core.knowledge_documents (
    document_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    project_id UUID NOT NULL,
    knowledge_base_id UUID NOT NULL,
    source_article_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, document_id, source_article_id),
    UNIQUE (knowledge_base_id, source_article_id),
    FOREIGN KEY (tenant_id, project_id, knowledge_base_id)
      REFERENCES geo_core.knowledge_bases(tenant_id, project_id, knowledge_base_id),
    FOREIGN KEY (tenant_id, project_id, source_article_id)
      REFERENCES geo_core.source_articles(tenant_id, portfolio_id, source_article_id)
);

-- This row is also the source link. The manifest FK disallows legacy inline-only sources.
CREATE TABLE geo_core.knowledge_document_versions (
    knowledge_version_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    document_id UUID NOT NULL,
    source_article_id UUID NOT NULL,
    article_version_id UUID NOT NULL,
    content_sha256 TEXT NOT NULL,
    object_kind TEXT GENERATED ALWAYS AS ('raw'::text) STORED,
    chunking_version TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, knowledge_version_id),
    UNIQUE (document_id, article_version_id),
    FOREIGN KEY (tenant_id, document_id, source_article_id)
      REFERENCES geo_core.knowledge_documents(tenant_id, document_id, source_article_id),
    FOREIGN KEY (tenant_id, source_article_id, article_version_id)
      REFERENCES geo_core.article_versions(tenant_id, source_article_id, version_id),
    FOREIGN KEY (article_version_id, object_kind, content_sha256)
      REFERENCES geo_core.retained_article_objects(article_version_id, object_kind, content_sha256)
);

CREATE TABLE geo_core.knowledge_chunks (
    knowledge_chunk_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    knowledge_version_id UUID NOT NULL,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    section_title TEXT NOT NULL,
    chunk_text TEXT NOT NULL CHECK (length(chunk_text) > 0),
    chunk_sha256 TEXT NOT NULL CHECK (chunk_sha256 ~ '^[0-9a-f]{64}$'),
    token_count INTEGER NOT NULL CHECK (token_count > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, knowledge_chunk_id),
    UNIQUE (knowledge_version_id, chunk_index),
    FOREIGN KEY (tenant_id, knowledge_version_id)
      REFERENCES geo_core.knowledge_document_versions(tenant_id, knowledge_version_id)
);

CREATE TABLE geo_core.knowledge_chunk_embeddings (
    tenant_id UUID NOT NULL,
    knowledge_chunk_id UUID NOT NULL,
    embedding_model TEXT NOT NULL CHECK (length(embedding_model) > 0),
    provider_version TEXT NOT NULL CHECK (length(provider_version) > 0),
    embedding_dimension INTEGER NOT NULL CHECK (embedding_dimension = 1024),
    is_mock BOOLEAN NOT NULL,
    embedding halfvec(1024) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (knowledge_chunk_id, embedding_model, provider_version, is_mock),
    FOREIGN KEY (tenant_id, knowledge_chunk_id)
      REFERENCES geo_core.knowledge_chunks(tenant_id, knowledge_chunk_id)
);

CREATE TABLE geo_core.knowledge_ingestion_jobs (
    job_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    project_id UUID NOT NULL,
    knowledge_base_id UUID NOT NULL,
    knowledge_version_id UUID,
    source_ref TEXT,
    status TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running','succeeded','failed','backfill_required')),
    failure_stage TEXT,
    error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    CHECK (
        (status='running' AND finished_at IS NULL AND error_code IS NULL AND knowledge_version_id IS NULL)
        OR (status='succeeded' AND finished_at IS NOT NULL AND error_code IS NULL AND knowledge_version_id IS NOT NULL)
        OR (status IN ('failed','backfill_required') AND finished_at IS NOT NULL AND error_code IS NOT NULL
            AND failure_stage IS NOT NULL AND knowledge_version_id IS NULL)
    ),
    FOREIGN KEY (tenant_id, project_id, knowledge_base_id)
      REFERENCES geo_core.knowledge_bases(tenant_id, project_id, knowledge_base_id),
    FOREIGN KEY (tenant_id, knowledge_version_id)
      REFERENCES geo_core.knowledge_document_versions(tenant_id, knowledge_version_id)
);
CREATE INDEX wp06_base_project ON geo_core.knowledge_documents (tenant_id,project_id,knowledge_base_id);
CREATE INDEX wp06_jobs_scope ON geo_core.knowledge_ingestion_jobs (tenant_id,project_id,knowledge_base_id);

DO $$
DECLARE relation text;
BEGIN
    FOREACH relation IN ARRAY ARRAY[
        'knowledge_bases','knowledge_documents','knowledge_document_versions',
        'knowledge_chunks','knowledge_chunk_embeddings','knowledge_ingestion_jobs'
    ] LOOP
        EXECUTE format('ALTER TABLE geo_core.%I ENABLE ROW LEVEL SECURITY', relation);
        EXECUTE format('ALTER TABLE geo_core.%I FORCE ROW LEVEL SECURITY', relation);
        EXECUTE format('CREATE POLICY tenant_isolation ON geo_core.%I TO role_prod_app USING '
            '(tenant_id=NULLIF(current_setting(''geo.tenant_id'',true),'''')::uuid)', relation);
        EXECUTE format('GRANT SELECT,INSERT ON geo_core.%I TO role_prod_app', relation);
    END LOOP;
END $$;
GRANT UPDATE (status,failure_stage,error_code,finished_at,knowledge_version_id)
    ON geo_core.knowledge_ingestion_jobs TO role_prod_app;
