"""Grant only the existing tenant-scoped query-cluster intent columns."""

from alembic import op

revision = "0015_wp11r1_query_context"
down_revision = "0014_wp11_plans"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        GRANT SELECT (query_cluster_id,tenant_id,intent_type,industry_id,created_at)
          ON geo_core.query_clusters TO role_prod_app
    """)


def downgrade() -> None:
    op.execute("""
        REVOKE SELECT (query_cluster_id,tenant_id,intent_type,industry_id,created_at)
          ON geo_core.query_clusters FROM role_prod_app
    """)
