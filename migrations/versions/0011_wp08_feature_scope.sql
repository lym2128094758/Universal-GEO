ALTER TABLE geo_core.article_diagnoses
    ADD CONSTRAINT wp08_diagnosis_version_identity
    UNIQUE (tenant_id,source_article_id,diagnosis_id,article_version_id,manifest_version);
ALTER TABLE geo_core.feature_values
    ADD COLUMN scope JSONB,
    ADD COLUMN scope_key TEXT GENERATED ALWAYS AS (scope::text) STORED,
    ADD COLUMN article_version_id UUID,
    ADD COLUMN manifest_version TEXT,
    ADD COLUMN available_at TIMESTAMPTZ,
    ADD COLUMN provenance JSONB,
    ADD CONSTRAINT wp08_scope_version_fk FOREIGN KEY (tenant_id,source_article_id,article_version_id)
      REFERENCES geo_core.article_versions(tenant_id,source_article_id,version_id),
    ADD CONSTRAINT wp08_scope_snapshot_fk FOREIGN KEY
      (tenant_id,source_article_id,diagnosis_id,article_version_id,manifest_version)
      REFERENCES geo_core.article_diagnoses(tenant_id,source_article_id,diagnosis_id,article_version_id,manifest_version),
    ADD CONSTRAINT wp08_scoped_identity CHECK (
        (scope IS NULL AND article_version_id IS NULL AND manifest_version IS NULL
         AND available_at IS NULL AND provenance IS NULL)
        OR
        (scope IS NOT NULL AND jsonb_typeof(scope)='object' AND length(scope::text)<=1200
         AND tenant_id IS NOT NULL AND diagnosis_id IS NOT NULL AND article_version_id IS NOT NULL
         AND manifest_version IS NOT NULL AND available_at IS NOT NULL
         AND provenance IS NOT NULL AND jsonb_typeof(provenance)='object'
         AND available_at <= as_of_ts)
    );
DROP INDEX geo_core.wp08_diagnosis_feature;
ALTER TABLE geo_core.feature_values
    DROP CONSTRAINT feature_values_feature_id_source_article_id_feature_version_key;
CREATE UNIQUE INDEX wp08_legacy_feature_identity ON geo_core.feature_values
    (feature_id, source_article_id, feature_version, as_of_ts) WHERE scope IS NULL;
CREATE UNIQUE INDEX wp08_diagnosis_feature ON geo_core.feature_values(diagnosis_id,feature_id)
    WHERE diagnosis_id IS NOT NULL AND scope IS NULL;
CREATE UNIQUE INDEX wp08_diagnosis_scoped_feature ON geo_core.feature_values(diagnosis_id,feature_id,scope_key)
    WHERE scope IS NOT NULL;
CREATE UNIQUE INDEX wp08_scoped_feature_identity ON geo_core.feature_values
    (tenant_id, article_version_id, feature_id, feature_version, manifest_version, scope_key, as_of_ts)
    WHERE scope IS NOT NULL;
CREATE INDEX wp08_scoped_feature_pit ON geo_core.feature_values
    (tenant_id, article_version_id, feature_id, feature_version, manifest_version, scope_key, as_of_ts DESC, computed_at DESC)
    WHERE scope IS NOT NULL;

ALTER TABLE geo_core.feature_values
    ADD COLUMN f_ev_dir_01 DOUBLE PRECISION GENERATED ALWAYS AS
      (CASE WHEN feature_id='F_EV_DIR' AND scope IS NOT NULL AND availability='AVAILABLE'
            THEN (value_jsonb->'value'->>'eb_uplift_mean')::double precision END) STORED,
    ADD COLUMN f_ev_dir_02 DOUBLE PRECISION GENERATED ALWAYS AS
      (CASE WHEN feature_id='F_EV_DIR' AND scope IS NOT NULL AND availability='AVAILABLE'
            THEN (value_jsonb->'value'->>'eb_ci_lo')::double precision END) STORED,
    ADD COLUMN f_ev_dir_03 DOUBLE PRECISION GENERATED ALWAYS AS
      (CASE WHEN feature_id='F_EV_DIR' AND scope IS NOT NULL AND availability='AVAILABLE'
            THEN (value_jsonb->'value'->>'sim_case_lift')::double precision END) STORED,
    ADD COLUMN f_ev_dir_04 DOUBLE PRECISION GENERATED ALWAYS AS
      (CASE WHEN feature_id='F_EV_DIR' AND scope IS NOT NULL AND availability='AVAILABLE'
            THEN (value_jsonb->'value'->>'neg_fail_rate_30d')::double precision END) STORED,
    ADD COLUMN f_ev_ctx_01 DOUBLE PRECISION GENERATED ALWAYS AS
      (CASE WHEN feature_id='F_EV_DIR' AND scope IS NOT NULL AND availability='AVAILABLE'
            THEN (value_jsonb->'value'->>'eb_ci_hi')::double precision END) STORED,
    ADD COLUMN f_ev_ctx_02 DOUBLE PRECISION GENERATED ALWAYS AS
      (CASE WHEN feature_id='F_EV_DIR' AND scope IS NOT NULL AND availability='AVAILABLE'
            THEN (value_jsonb->'value'->>'ci_width')::double precision END) STORED,
    ADD COLUMN f_ev_ctx_03 DOUBLE PRECISION GENERATED ALWAYS AS
      (CASE WHEN feature_id='F_EV_DIR' AND scope IS NOT NULL AND availability='AVAILABLE'
            THEN (value_jsonb->'value'->>'log_n_eff')::double precision END) STORED,
    ADD COLUMN f_ev_ctx_04 DOUBLE PRECISION GENERATED ALWAYS AS
      (CASE WHEN feature_id='F_EV_DIR' AND scope IS NOT NULL AND availability='AVAILABLE'
            THEN (value_jsonb->'value'->>'recency_decay')::double precision END) STORED,
    ADD COLUMN f_ev_ctx_05 DOUBLE PRECISION GENERATED ALWAYS AS
      (CASE WHEN feature_id='F_EV_DIR' AND scope IS NOT NULL AND availability='AVAILABLE'
            THEN (value_jsonb->'value'->>'trend_slope')::double precision END) STORED,
    ADD COLUMN f_ev_ctx_06 DOUBLE PRECISION GENERATED ALWAYS AS
      (CASE WHEN feature_id='F_EV_DIR' AND scope IS NOT NULL AND availability='AVAILABLE'
            THEN (value_jsonb->'value'->>'evidence_tier_score')::double precision END) STORED,
    ADD COLUMN f_ev_ctx_07 DOUBLE PRECISION GENERATED ALWAYS AS
      (CASE WHEN feature_id='F_EV_DIR' AND scope IS NOT NULL AND availability='AVAILABLE'
            THEN (value_jsonb->'value'->>'sim_case_sim')::double precision END) STORED,
    ADD COLUMN f_ev_ctx_08 DOUBLE PRECISION GENERATED ALWAYS AS
      (CASE WHEN feature_id='F_EV_DIR' AND scope IS NOT NULL AND availability='AVAILABLE'
            THEN (value_jsonb->'value'->>'industry_platform_delta')::double precision END) STORED;
ALTER TABLE geo_core.feature_values ADD CONSTRAINT wp08_complete_evidence CHECK (
    scope IS NULL OR feature_id <> 'F_EV_DIR' OR availability <> 'AVAILABLE' OR (
        jsonb_typeof(value_jsonb->'value')='object' AND
        (value_jsonb->'value') - ARRAY['eb_uplift_mean','eb_ci_lo','sim_case_lift','neg_fail_rate_30d','eb_ci_hi','ci_width','log_n_eff','recency_decay','trend_slope','evidence_tier_score','sim_case_sim','industry_platform_delta'] = '{}'::jsonb
        AND COALESCE(jsonb_typeof(value_jsonb->'value'->'eb_uplift_mean')='number',false)
        AND COALESCE(jsonb_typeof(value_jsonb->'value'->'eb_ci_lo')='number',false)
        AND COALESCE(jsonb_typeof(value_jsonb->'value'->'sim_case_lift')='number',false)
        AND COALESCE(jsonb_typeof(value_jsonb->'value'->'neg_fail_rate_30d')='number',false)
        AND COALESCE(jsonb_typeof(value_jsonb->'value'->'eb_ci_hi')='number',false)
        AND COALESCE(jsonb_typeof(value_jsonb->'value'->'ci_width')='number',false)
        AND COALESCE(jsonb_typeof(value_jsonb->'value'->'log_n_eff')='number',false)
        AND COALESCE(jsonb_typeof(value_jsonb->'value'->'recency_decay')='number',false)
        AND COALESCE(jsonb_typeof(value_jsonb->'value'->'trend_slope')='number',false)
        AND COALESCE(jsonb_typeof(value_jsonb->'value'->'evidence_tier_score')='number',false)
        AND COALESCE(jsonb_typeof(value_jsonb->'value'->'sim_case_sim')='number',false)
        AND COALESCE(jsonb_typeof(value_jsonb->'value'->'industry_platform_delta')='number',false)
        AND f_ev_dir_04 BETWEEN -1 AND 0 AND f_ev_ctx_02 >= 0
    )
);
