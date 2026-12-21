-- Execute as the database migration administrator after creating the schemas.
DO $$
DECLARE
    name text;
BEGIN
    FOREACH name IN ARRAY ARRAY['role_prod_app', 'role_trainer_ro', 'role_discovery_ro']
    LOOP
        BEGIN
            EXECUTE format(
                'CREATE ROLE %I NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS',
                name
            );
        EXCEPTION WHEN duplicate_object OR unique_violation THEN
            NULL;
        END;
        IF EXISTS (
            SELECT 1 FROM pg_roles WHERE rolname = name AND
                (rolcanlogin OR rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication)
        ) OR EXISTS (
            SELECT 1 FROM pg_auth_members
            WHERE member = (SELECT oid FROM pg_roles WHERE rolname = name)
        ) THEN
            RAISE EXCEPTION 'Unexpected privileges for GEO group role %', name;
        END IF;
    END LOOP;
END;
$$;

REVOKE ALL ON ALL TABLES IN SCHEMA geo_core FROM role_discovery_ro;
REVOKE ALL ON ALL TABLES IN SCHEMA geo_core FROM role_trainer_ro;
REVOKE ALL ON SCHEMA geo_core FROM role_discovery_ro;
REVOKE CREATE ON SCHEMA geo_core FROM role_trainer_ro;
REVOKE ALL ON SCHEMA geo_discovery FROM role_prod_app, role_trainer_ro;
GRANT USAGE, CREATE ON SCHEMA geo_discovery TO role_discovery_ro;

GRANT USAGE ON SCHEMA geo_core TO role_prod_app, role_trainer_ro;
GRANT SELECT ON geo_core.industries, geo_core.ai_platforms, geo_core.embedding_spaces
    TO role_prod_app, role_trainer_ro;
GRANT SELECT ON geo_core.geo_strategies, geo_core.factual_claims, geo_core.client_materials
    TO role_prod_app;
GRANT SELECT, INSERT ON geo_core.content_portfolios, geo_core.source_articles,
    geo_core.article_versions, geo_core.controlled_experiments TO role_prod_app;
GRANT UPDATE (portfolio_name, domain) ON geo_core.content_portfolios TO role_prod_app;
