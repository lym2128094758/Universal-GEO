ALTER TABLE geo_core.source_articles
    ADD CONSTRAINT wp05_source_family UNIQUE (tenant_id, source_article_id, root_family_id);

CREATE TABLE geo_core.retained_article_objects (
    tenant_id UUID NOT NULL,
    source_article_id UUID NOT NULL,
    article_version_id UUID NOT NULL,
    root_family_id UUID NOT NULL,
    version_num INTEGER NOT NULL CHECK (version_num >= 1),
    input_format TEXT NOT NULL CHECK (input_format IN ('text','markdown','html')),
    object_kind TEXT NOT NULL CHECK (object_kind IN ('raw','snapshot')),
    object_name TEXT NOT NULL CHECK (object_name ~ '^[a-z0-9][a-z0-9_-]{0,127}$'),
    content_type TEXT NOT NULL CHECK (length(content_type) > 0),
    content_sha256 TEXT NOT NULL CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
    raw_object_uri TEXT NOT NULL UNIQUE CHECK (length(raw_object_uri) > 0),
    raw_content_length INTEGER NOT NULL CHECK (raw_content_length > 0),
    object_version TEXT NOT NULL CHECK (length(object_version) > 0),
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (article_version_id, object_kind, content_sha256),
    FOREIGN KEY (tenant_id, source_article_id, root_family_id)
        REFERENCES geo_core.source_articles(tenant_id, source_article_id, root_family_id),
    FOREIGN KEY (tenant_id, source_article_id, article_version_id)
        REFERENCES geo_core.article_versions(tenant_id, source_article_id, version_id)
);
CREATE UNIQUE INDEX ux_retained_raw ON geo_core.retained_article_objects (article_version_id)
    WHERE object_kind='raw';
ALTER TABLE geo_core.retained_article_objects ENABLE ROW LEVEL SECURITY;
ALTER TABLE geo_core.retained_article_objects FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON geo_core.retained_article_objects
    USING (tenant_id = NULLIF(current_setting('geo.tenant_id', true), '')::uuid);
GRANT SELECT, INSERT ON geo_core.retained_article_objects TO role_prod_app;

CREATE FUNCTION geo_core.validate_retained_object() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'retained object manifests are immutable' USING ERRCODE='23514';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM geo_core.article_versions v
        WHERE v.version_id=NEW.article_version_id AND v.tenant_id=NEW.tenant_id
          AND v.source_article_id=NEW.source_article_id AND v.version_num+1=NEW.version_num
          AND (NEW.object_kind <> 'raw' OR (
              v.structured_meta->>'content_sha256'=NEW.content_sha256
              AND v.structured_meta->>'input_format'=NEW.input_format
              AND v.structured_meta->>'raw_body_uri'=NEW.raw_object_uri
          ))
    ) THEN
        RAISE EXCEPTION 'manifest disagrees with article version' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER validate_retained_object
    BEFORE INSERT OR UPDATE OR DELETE ON geo_core.retained_article_objects
    FOR EACH ROW EXECUTE FUNCTION geo_core.validate_retained_object();

CREATE FUNCTION geo_core.require_retained_raw() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (current_user='role_prod_app' OR NEW.structured_meta->>'retention_schema'='1') AND NOT EXISTS (
        SELECT 1 FROM geo_core.retained_article_objects
        WHERE article_version_id=NEW.version_id AND tenant_id=NEW.tenant_id AND object_kind='raw'
    ) THEN
        RAISE EXCEPTION 'WP05 version requires raw manifest' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE CONSTRAINT TRIGGER require_retained_raw AFTER INSERT ON geo_core.article_versions
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION geo_core.require_retained_raw();

ALTER TABLE geo_core.lineage_edges ADD COLUMN tenant_id UUID REFERENCES geo_core.tenants(tenant_id);
CREATE UNIQUE INDEX ux_version_parent_edge ON geo_core.lineage_edges (dst_entity_id)
    WHERE relation_type='VERSION_PARENT';
ALTER TABLE geo_core.lineage_edges ENABLE ROW LEVEL SECURITY;
ALTER TABLE geo_core.lineage_edges FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON geo_core.lineage_edges TO role_prod_app
    USING (relation_type='VERSION_PARENT'
           AND tenant_id = NULLIF(current_setting('geo.tenant_id', true), '')::uuid);
GRANT SELECT, INSERT ON geo_core.lineage_edges TO role_prod_app;

CREATE FUNCTION geo_core.validate_version_lineage() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM geo_core.article_versions child JOIN geo_core.article_versions parent
          ON child.parent_version_id=parent.version_id
         AND child.tenant_id=parent.tenant_id AND child.source_article_id=parent.source_article_id
        WHERE child.version_id=NEW.dst_entity_id AND parent.version_id=NEW.src_entity_id
          AND child.tenant_id=NEW.tenant_id
          AND NEW.src_entity_type='article_version' AND NEW.dst_entity_type='article_version'
    ) THEN
        RAISE EXCEPTION 'invalid version lineage' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER validate_version_lineage BEFORE INSERT OR UPDATE ON geo_core.lineage_edges
    FOR EACH ROW WHEN (NEW.relation_type='VERSION_PARENT')
    EXECUTE FUNCTION geo_core.validate_version_lineage();

CREATE FUNCTION geo_core.freeze_version_lineage() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'version lineage is immutable' USING ERRCODE='23514';
END $$;
CREATE TRIGGER freeze_version_lineage BEFORE UPDATE OR DELETE ON geo_core.lineage_edges
    FOR EACH ROW WHEN (OLD.relation_type='VERSION_PARENT')
    EXECUTE FUNCTION geo_core.freeze_version_lineage();

INSERT INTO geo_core.lineage_edges
    (src_entity_type, src_entity_id, dst_entity_type, dst_entity_id, relation_type, tenant_id, created_at)
SELECT 'article_version', parent_version_id, 'article_version', version_id, 'VERSION_PARENT', tenant_id, created_at
FROM geo_core.article_versions WHERE parent_version_id IS NOT NULL
ON CONFLICT DO NOTHING;

CREATE FUNCTION geo_core.append_version_lineage() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO geo_core.lineage_edges
        (src_entity_type, src_entity_id, dst_entity_type, dst_entity_id, relation_type, tenant_id)
    VALUES ('article_version', NEW.parent_version_id, 'article_version', NEW.version_id, 'VERSION_PARENT', NEW.tenant_id)
    ON CONFLICT DO NOTHING;
    RETURN NEW;
END $$;
CREATE TRIGGER append_version_lineage AFTER INSERT ON geo_core.article_versions
    FOR EACH ROW WHEN (NEW.parent_version_id IS NOT NULL)
    EXECUTE FUNCTION geo_core.append_version_lineage();
