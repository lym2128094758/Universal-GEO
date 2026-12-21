ALTER TABLE geo_core.brands
    ADD CONSTRAINT wp04_brand_tenant_key UNIQUE (tenant_id, brand_id);
ALTER TABLE geo_core.products_services
    ADD CONSTRAINT wp04_product_tenant_brand_key UNIQUE (tenant_id, brand_id, product_id);

ALTER TABLE geo_core.content_portfolios
    ADD COLUMN description TEXT NOT NULL DEFAULT '',
    ADD COLUMN status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived')),
    ADD COLUMN updated_at TIMESTAMPTZ,
    ADD COLUMN industry_id TEXT REFERENCES geo_core.industries(industry_id),
    ADD COLUMN brand_id UUID,
    ADD COLUMN product_id UUID,
    ADD COLUMN target_platform_ids TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN project_config JSONB NOT NULL DEFAULT '{}'::jsonb,
    ADD CHECK (product_id IS NULL OR brand_id IS NOT NULL),
    ADD CHECK (jsonb_typeof(project_config) = 'object'),
    ADD FOREIGN KEY (tenant_id, brand_id) REFERENCES geo_core.brands(tenant_id, brand_id),
    ADD FOREIGN KEY (tenant_id, brand_id, product_id)
        REFERENCES geo_core.products_services(tenant_id, brand_id, product_id);

CREATE INDEX ix_article_versions_tenant_content_sha256
    ON geo_core.article_versions (tenant_id, (structured_meta->>'content_sha256'));
CREATE UNIQUE INDEX ux_article_versions_content_sha256
    ON geo_core.article_versions (source_article_id, (structured_meta->>'content_sha256'))
    WHERE structured_meta ? 'content_sha256';

CREATE TABLE geo_core.project_write_requests (
    tenant_id UUID NOT NULL REFERENCES geo_core.tenants(tenant_id),
    operation TEXT NOT NULL,
    idempotency_key TEXT NOT NULL CHECK (length(idempotency_key) BETWEEN 1 AND 200),
    request_sha256 TEXT NOT NULL CHECK (request_sha256 ~ '^[0-9a-f]{64}$'),
    response_jsonb JSONB,
    http_status SMALLINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation, idempotency_key),
    CHECK ((response_jsonb IS NULL) = (http_status IS NULL))
);
ALTER TABLE geo_core.project_write_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE geo_core.project_write_requests FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON geo_core.project_write_requests
    USING (tenant_id = NULLIF(current_setting('geo.tenant_id', true), '')::uuid);

GRANT SELECT ON geo_core.brands, geo_core.products_services TO role_prod_app;
GRANT UPDATE (description, status, updated_at, industry_id, brand_id, product_id,
    target_platform_ids, project_config) ON geo_core.content_portfolios TO role_prod_app;
GRANT SELECT, INSERT ON geo_core.project_write_requests TO role_prod_app;
GRANT UPDATE (response_jsonb, http_status) ON geo_core.project_write_requests TO role_prod_app;
