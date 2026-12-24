"""Compare a Pilot-002 retained query without granting raw query reads."""

from alembic import op

revision = "0025_pilot002_query"
down_revision = "0024_inkstone_billing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION geo_core.matches_pilot002_query(
            expected_project uuid, expected_query uuid, supplied_query text, at_time timestamptz
        ) RETURNS boolean
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = pg_catalog
        AS $$
            SELECT EXISTS (
                SELECT 1
                FROM geo_core.content_portfolios p
                JOIN geo_core.user_queries q ON q.tenant_id=p.tenant_id
                JOIN geo_core.query_clusters c ON c.tenant_id=q.tenant_id AND c.query_cluster_id=q.query_cluster_id
                WHERE p.portfolio_id=expected_project
                  AND p.tenant_id::text=current_setting('geo.tenant_id',true)
                  AND p.project_config @> jsonb_build_object('isolated_unpublished',true,'geo_model_002_r1',true)
                  AND q.query_id=expected_query AND q.created_at<=at_time AND c.created_at<=at_time
                  AND q.raw_user_query=supplied_query
                  AND (c.industry_id IS NULL OR c.industry_id=p.industry_id)
            )
        $$;
        REVOKE ALL ON FUNCTION geo_core.matches_pilot002_query(uuid,uuid,text,timestamptz) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION geo_core.matches_pilot002_query(uuid,uuid,text,timestamptz) TO role_prod_app;
    """)


def downgrade() -> None:
    op.execute(
        "DROP FUNCTION geo_core.matches_pilot002_query(uuid,uuid,text,timestamptz)"
    )
