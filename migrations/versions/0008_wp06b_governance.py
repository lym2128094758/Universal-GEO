"""Governed material and bitemporal fact workflows."""

from pathlib import Path

from alembic import op

revision = "0008_wp06b_governance"
down_revision = "0007_wp06_knowledge"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS(SELECT 1 FROM geo_core.client_materials WHERE project_id IS NOT NULL)
             OR EXISTS(SELECT 1 FROM geo_core.fact_candidates) THEN
            RAISE EXCEPTION 'Preserve governed material and fact history before downgrade';
          END IF;
        END $$;
        DROP VIEW geo_core.restricted_material_versions, geo_core.active_materials;
        DROP TRIGGER confirm_fact_source ON geo_core.factual_claims;
        DROP FUNCTION geo_core.confirm_fact_source();
        DROP TRIGGER guard_material_revocation ON geo_core.client_materials;
        DROP FUNCTION geo_core.guard_material_revocation();
        DROP TRIGGER guard_fact_history ON geo_core.factual_claims;
        DROP FUNCTION geo_core.guard_fact_history();
        DROP TRIGGER guard_managed_material ON geo_core.client_materials;
        DROP FUNCTION geo_core.guard_managed_material();
        REVOKE INSERT, UPDATE ON geo_core.client_materials FROM role_prod_app;
        REVOKE UPDATE (source_tier,consent_revoked_at,tier_basis,revoke_reason,revoked_by)
            ON geo_core.client_materials FROM role_prod_app;
        REVOKE INSERT, UPDATE ON geo_core.factual_claims FROM role_prod_app;
        REVOKE UPDATE (sys_period,claim_status) ON geo_core.factual_claims FROM role_prod_app;
        REVOKE INSERT ON geo_core.audit_logs FROM role_prod_app;
        ALTER TABLE geo_core.factual_claims DROP COLUMN fact_series_id, DROP COLUMN project_id,
            DROP COLUMN candidate_id, DROP COLUMN fact_revision;
        DROP TABLE geo_core.fact_candidates;
        ALTER TABLE geo_core.knowledge_chunks DROP COLUMN heading_breadcrumb;
        ALTER TABLE geo_core.client_materials DROP COLUMN project_id, DROP COLUMN article_version_id,
            DROP COLUMN corpus_zone, DROP COLUMN origin_ref, DROP COLUMN tier_basis,
            DROP COLUMN approved_by, DROP COLUMN approved_at, DROP COLUMN allow_production_use,
            DROP COLUMN consent_expires_at, DROP COLUMN revoke_reason, DROP COLUMN revoked_by;
    """)
