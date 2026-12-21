ALTER TABLE geo_core.feature_registry ADD COLUMN manifest_sha256 TEXT
    CHECK (manifest_sha256 ~ '^[0-9a-f]{64}$');
ALTER TABLE geo_core.article_diagnoses
    ADD COLUMN article_version_id UUID,
    ADD COLUMN decided_at TIMESTAMPTZ,
    ADD COLUMN manifest_version TEXT,
    ADD COLUMN manifest_sha256 TEXT CHECK (manifest_sha256 ~ '^[0-9a-f]{64}$'),
    ADD COLUMN snapshot_jsonb JSONB,
    ADD COLUMN trace_id UUID,
    ADD COLUMN diagnosis_status TEXT CHECK (diagnosis_status IN ('completed','failed')),
    ADD UNIQUE (tenant_id, source_article_id, diagnosis_id),
    ADD FOREIGN KEY (tenant_id, source_article_id, article_version_id)
      REFERENCES geo_core.article_versions(tenant_id, source_article_id, version_id),
    ADD CHECK (article_version_id IS NULL OR (
        decided_at IS NOT NULL AND manifest_version IS NOT NULL AND manifest_sha256 IS NOT NULL
        AND snapshot_jsonb IS NOT NULL AND trace_id IS NOT NULL AND diagnosis_status IS NOT NULL
    ));
CREATE INDEX wp08_diagnosis_version ON geo_core.article_diagnoses(tenant_id,article_version_id,decided_at);

ALTER TABLE geo_core.feature_values
    ADD COLUMN tenant_id UUID,
    ADD COLUMN diagnosis_id UUID,
    ADD COLUMN value_jsonb JSONB,
    ADD COLUMN availability TEXT CHECK (availability IN (
        'AVAILABLE','MISSING','UNCERTAIN','NOT_APPLICABLE','MODEL_UNAVAILABLE','UNKNOWN','ERROR'
    )),
    ADD FOREIGN KEY (tenant_id,source_article_id,diagnosis_id)
      REFERENCES geo_core.article_diagnoses(tenant_id,source_article_id,diagnosis_id),
    ADD CHECK (diagnosis_id IS NULL OR (tenant_id IS NOT NULL AND availability IS NOT NULL
        AND value_jsonb IS NOT NULL AND (numeric_value IS NULL OR availability='AVAILABLE')));
CREATE UNIQUE INDEX wp08_diagnosis_feature ON geo_core.feature_values(diagnosis_id,feature_id)
    WHERE diagnosis_id IS NOT NULL;
ALTER TABLE geo_core.feature_values ENABLE ROW LEVEL SECURITY;
ALTER TABLE geo_core.feature_values FORCE ROW LEVEL SECURITY;
CREATE POLICY wp08_feature_tenant ON geo_core.feature_values TO role_prod_app
    USING (tenant_id=NULLIF(current_setting('geo.tenant_id',true),'')::uuid);
GRANT SELECT ON geo_core.feature_registry TO role_prod_app;
GRANT SELECT,INSERT ON geo_core.article_diagnoses,geo_core.feature_values TO role_prod_app;

