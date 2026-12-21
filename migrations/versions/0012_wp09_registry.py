"""Versioned seed definitions, relation metadata and tenant strategy policies."""

from pathlib import Path

from alembic import op

from geo.infrastructure.db.repos.strategy_repo import register_seed
from geo.strategies.loader import load_seed

revision = "0012_wp09_registry"
down_revision = "0011_wp08_feature_scope"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))
    register_seed(op.get_bind(), load_seed())


def downgrade() -> None:
    op.execute("""
    DO $$ BEGIN
      IF EXISTS (SELECT 1 FROM geo_core.strategy_use_policies)
        OR EXISTS (SELECT 1 FROM geo_core.strategy_transition_evidence e
          JOIN geo_core.geo_strategies s USING (strategy_id,strategy_version) WHERE s.catalog_revision IS NOT NULL)
        OR EXISTS (SELECT 1 FROM geo_core.audit_logs a JOIN geo_core.geo_strategies s
          ON s.strategy_id=a.target_entity WHERE a.action_type='STRATEGY_TRANSITION' AND s.catalog_revision IS NOT NULL)
        OR EXISTS (SELECT 1 FROM geo_core.geo_strategies
           WHERE catalog_revision IS NOT NULL AND lifecycle_status <> 'S2_CANDIDATE_DSL')
      THEN RAISE EXCEPTION 'Preserve WP09 policy and approval history before downgrade'; END IF;
    END $$;
    DROP VIEW geo_core.strategy_project_approvals, geo_core.strategy_lifecycle_history;
    DROP TABLE geo_core.strategy_use_policies, geo_core.strategy_operations, geo_core.strategy_research_evidence;
    DROP TRIGGER wp09_keep_edges ON geo_core.strategy_graph_edges;
    DROP TRIGGER wp09_keep_strategy ON geo_core.geo_strategies;
    DROP FUNCTION geo_core.wp09_immutable_definition();
    DELETE FROM geo_core.strategy_graph_edges WHERE catalog_revision='wp09-seeds-v1';
    ALTER TABLE geo_core.geo_strategies DISABLE TRIGGER freeze_strategy_definition;
    DELETE FROM geo_core.geo_strategies WHERE catalog_revision='wp09-seeds-v1';
    ALTER TABLE geo_core.geo_strategies ENABLE TRIGGER freeze_strategy_definition;
    REVOKE SELECT ON geo_core.strategy_graph_edges FROM role_prod_app;
    DROP INDEX geo_core.wp09_relation_identity;
    ALTER TABLE geo_core.strategy_graph_edges DROP CONSTRAINT strategy_graph_edges_edge_type_check;
    ALTER TABLE geo_core.strategy_graph_edges DROP COLUMN src_version, DROP COLUMN dst_version,
      DROP COLUMN catalog_revision,DROP COLUMN relation_condition;
    ALTER TABLE geo_core.strategy_graph_edges ADD CONSTRAINT strategy_graph_edges_edge_type_check
      CHECK (edge_type IN ('CONFLICTS_WITH','PRECEDES','SYNERGIZES_WITH'));
    ALTER TABLE geo_core.geo_strategies DROP COLUMN catalog_revision,DROP COLUMN catalog_metadata;
    """)
