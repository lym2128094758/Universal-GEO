ALTER TABLE geo_core.knowledge_chunks ADD COLUMN heading_breadcrumb TEXT NOT NULL DEFAULT '';
ALTER TABLE geo_core.client_materials
    ADD COLUMN project_id UUID,
    ADD COLUMN article_version_id UUID REFERENCES geo_core.article_versions(version_id),
    ADD COLUMN corpus_zone TEXT CHECK (corpus_zone IN ('fact','case','external','research')),
    ADD COLUMN origin_ref TEXT,
    ADD COLUMN tier_basis TEXT,
    ADD COLUMN approved_by TEXT,
    ADD COLUMN approved_at TIMESTAMPTZ,
    ADD COLUMN allow_production_use BOOLEAN NOT NULL DEFAULT false,
    ADD COLUMN consent_expires_at TIMESTAMPTZ,
    ADD COLUMN revoke_reason TEXT,
    ADD COLUMN revoked_by TEXT,
    ADD UNIQUE (tenant_id, project_id, material_id),
    ADD FOREIGN KEY (tenant_id, project_id) REFERENCES geo_core.content_portfolios(tenant_id, portfolio_id),
    ADD CHECK (project_id IS NULL OR (
        article_version_id IS NOT NULL AND corpus_zone IS NOT NULL AND origin_ref IS NOT NULL
        AND tier_basis IS NOT NULL AND approved_by IS NOT NULL AND approved_at IS NOT NULL
        AND (zone_type <> 'fact' OR source_tier <> 'D')
        AND (corpus_zone <> 'fact' OR zone_type='fact')
    ));
CREATE INDEX wp06b_material_version ON geo_core.client_materials(tenant_id,article_version_id);
CREATE FUNCTION geo_core.guard_managed_material() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.project_id IS NULL AND current_user <> 'role_prod_app' THEN RETURN NEW; END IF;
    IF NOT EXISTS (
        SELECT 1 FROM geo_core.retained_article_objects r
        JOIN geo_core.source_articles a USING (tenant_id,source_article_id)
        WHERE r.tenant_id=NEW.tenant_id AND r.article_version_id=NEW.article_version_id
          AND a.portfolio_id=NEW.project_id AND r.object_kind='raw'
          AND r.content_sha256=NEW.sha256_hash AND r.raw_object_uri=NEW.raw_object_uri
    ) THEN RAISE EXCEPTION 'Material must match project-scoped P0 evidence' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER guard_managed_material BEFORE INSERT ON geo_core.client_materials
    FOR EACH ROW EXECUTE FUNCTION geo_core.guard_managed_material();
CREATE VIEW geo_core.active_materials WITH (security_invoker=true, security_barrier=true) AS
SELECT * FROM geo_core.client_materials WHERE approved_at IS NOT NULL AND allow_production_use
  AND consent_revoked_at IS NULL AND (consent_expires_at IS NULL OR consent_expires_at > statement_timestamp());

-- Block raw or indexed derivatives of revoked or expired materials.
CREATE VIEW geo_core.restricted_material_versions WITH (security_invoker=true, security_barrier=true) AS
WITH RECURSIVE restricted(tenant_id, version_id) AS (
    SELECT tenant_id, article_version_id FROM geo_core.client_materials WHERE article_version_id IS NOT NULL
      AND (consent_revoked_at IS NOT NULL OR NOT allow_production_use OR consent_expires_at <= statement_timestamp())
    UNION
    SELECT v.tenant_id,v.version_id FROM geo_core.article_versions v
    JOIN restricted r ON v.tenant_id=r.tenant_id AND v.parent_version_id=r.version_id
)
SELECT tenant_id,version_id FROM restricted;

CREATE TABLE geo_core.fact_candidates (
    candidate_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    project_id UUID NOT NULL,
    material_id UUID NOT NULL,
    submitted_by TEXT NOT NULL,
    payload JSONB NOT NULL CHECK (jsonb_typeof(payload)='object'),
    confirmed_by TEXT,
    confirmed_at TIMESTAMPTZ,
    claim_id UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (tenant_id,project_id,material_id)
      REFERENCES geo_core.client_materials(tenant_id,project_id,material_id),
    CHECK ((confirmed_by IS NULL AND confirmed_at IS NULL AND claim_id IS NULL)
        OR (confirmed_by IS NOT NULL AND confirmed_at IS NOT NULL AND claim_id IS NOT NULL))
);
ALTER TABLE geo_core.fact_candidates ENABLE ROW LEVEL SECURITY;
ALTER TABLE geo_core.fact_candidates FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON geo_core.fact_candidates TO role_prod_app
    USING(tenant_id=NULLIF(current_setting('geo.tenant_id',true),'')::uuid);
ALTER TABLE geo_core.factual_claims
    ADD COLUMN fact_series_id UUID,
    ADD COLUMN project_id UUID,
    ADD COLUMN candidate_id UUID REFERENCES geo_core.fact_candidates(candidate_id),
    ADD COLUMN fact_revision INTEGER CHECK (fact_revision > 0),
    ADD FOREIGN KEY (tenant_id,project_id,source_material_id)
        REFERENCES geo_core.client_materials(tenant_id,project_id,material_id),
    ADD CHECK (fact_series_id IS NULL OR (
        project_id IS NOT NULL AND candidate_id IS NOT NULL AND fact_revision IS NOT NULL
        AND NOT isempty(sys_period) AND lower_inc(sys_period) AND NOT upper_inc(sys_period))),
    ADD CONSTRAINT wp06b_bitemporal_exclusion EXCLUDE USING gist
      (tenant_id WITH =, fact_series_id WITH =, valid_period WITH &&, sys_period WITH &&)
      WHERE (fact_series_id IS NOT NULL);
CREATE UNIQUE INDEX wp06b_fact_revision ON geo_core.factual_claims (tenant_id,fact_series_id,fact_revision)
    WHERE fact_series_id IS NOT NULL;
CREATE UNIQUE INDEX wp06b_confirmed_candidate ON geo_core.factual_claims (candidate_id)
    WHERE candidate_id IS NOT NULL;

CREATE FUNCTION geo_core.confirm_fact_source() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.fact_series_id IS NULL AND current_user <> 'role_prod_app' THEN RETURN NEW; END IF;
    IF NOT EXISTS (
      SELECT 1 FROM geo_core.fact_candidates c JOIN geo_core.active_materials m
        ON m.tenant_id=c.tenant_id AND m.project_id=c.project_id AND m.material_id=c.material_id
      JOIN geo_core.article_versions v ON v.tenant_id=m.tenant_id AND v.version_id=m.article_version_id
      WHERE c.candidate_id=NEW.candidate_id AND c.tenant_id=NEW.tenant_id AND c.project_id=NEW.project_id
        AND c.material_id=NEW.source_material_id AND m.zone_type='fact' AND m.corpus_zone='fact'
        AND m.source_tier=NEW.source_tier AND m.source_tier <> 'D'
        AND c.claim_id=NEW.claim_id AND c.confirmed_by IS NOT NULL
        AND v.origin_type <> 'system_generated'
        AND EXISTS (SELECT 1 FROM geo_core.retained_article_objects r
                    WHERE r.article_version_id=v.version_id AND r.tenant_id=m.tenant_id AND r.object_kind='raw'
                      AND r.content_sha256=m.sha256_hash AND r.raw_object_uri=m.raw_object_uri)
        AND NOT EXISTS (SELECT 1 FROM geo_core.restricted_material_versions r WHERE r.version_id=v.version_id)
        AND NOT EXISTS (
          WITH RECURSIVE chain AS (
            SELECT version_id,parent_version_id,origin_type FROM geo_core.article_versions WHERE version_id=v.version_id
            UNION ALL
            SELECT p.version_id,p.parent_version_id,p.origin_type FROM geo_core.article_versions p
            JOIN chain ch ON p.version_id=ch.parent_version_id
          ) SELECT 1 FROM chain WHERE origin_type='system_generated'
        )
    ) THEN RAISE EXCEPTION 'Fact has no approved and eligible source' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER confirm_fact_source BEFORE INSERT ON geo_core.factual_claims
    FOR EACH ROW EXECUTE FUNCTION geo_core.confirm_fact_source();

CREATE FUNCTION geo_core.guard_material_revocation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.consent_revoked_at IS NOT NULL AND
      ROW(NEW.consent_revoked_at,NEW.revoke_reason,NEW.revoked_by,NEW.source_tier)
       IS DISTINCT FROM ROW(OLD.consent_revoked_at,OLD.revoke_reason,OLD.revoked_by,OLD.source_tier)
    THEN RAISE EXCEPTION 'Material revocation is retained' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER guard_material_revocation BEFORE UPDATE ON geo_core.client_materials
    FOR EACH ROW EXECUTE FUNCTION geo_core.guard_material_revocation();

CREATE FUNCTION geo_core.guard_fact_history() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.fact_series_id IS NOT NULL AND current_user='role_prod_app' AND
       (NOT upper_inf(OLD.sys_period) OR lower(OLD.sys_period) IS DISTINCT FROM lower(NEW.sys_period)
        OR upper_inf(NEW.sys_period) OR upper(NEW.sys_period)>clock_timestamp()
        OR NEW.claim_status<>'SUPERSEDED')
    THEN RAISE EXCEPTION 'Managed history permits closing the current system interval only' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER guard_fact_history BEFORE UPDATE ON geo_core.factual_claims
    FOR EACH ROW EXECUTE FUNCTION geo_core.guard_fact_history();

GRANT SELECT ON geo_core.active_materials,geo_core.restricted_material_versions TO role_prod_app;
GRANT INSERT ON geo_core.client_materials,geo_core.factual_claims,geo_core.audit_logs TO role_prod_app;
GRANT UPDATE (source_tier,tier_basis,consent_revoked_at,revoke_reason,revoked_by)
    ON geo_core.client_materials TO role_prod_app;
GRANT UPDATE (sys_period,claim_status) ON geo_core.factual_claims TO role_prod_app;
GRANT SELECT,INSERT ON geo_core.fact_candidates TO role_prod_app;
GRANT UPDATE (confirmed_by,confirmed_at,claim_id) ON geo_core.fact_candidates TO role_prod_app;
