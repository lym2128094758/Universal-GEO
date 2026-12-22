from datetime import UTC, datetime, timedelta

from sqlalchemy import text

from geo.infrastructure.db.repos.strategy_review import claim, complete, scan


def test_review_queue_tenant_deduplication_and_lease(wp04):
    tenant, other = wp04.tenants
    with wp04.db.begin() as db:
        platform = db.scalar(
            text(
                "SELECT platform_id FROM geo_core.ai_platforms ORDER BY platform_id LIMIT 1"
            )
        )
        strategy, version = db.execute(
            text("""
            SELECT strategy_id,strategy_version FROM geo_core.geo_strategies
            WHERE strategy_id='STR_CORE_0001'
        """)
        ).one()
        db.execute(
            text("""
            INSERT INTO geo_core.strategy_use_policies(
              tenant_id,strategy_id,strategy_version,platform_id,policy_version,
              valid_from,valid_until,recorded_at,source_reference
            ) VALUES (:tenant,:strategy,:version,:platform,1,'2020-01-01','2021-01-01','2020-01-01','fixture:policy')
        """),
            {
                "tenant": tenant,
                "strategy": strategy,
                "version": version,
                "platform": platform,
            },
        )
        db.execute(text("SET LOCAL ROLE role_prod_app"))
        db.scalar(
            text("SELECT set_config('geo.tenant_id',:id,true)"), {"id": str(tenant)}
        )
        now = datetime.now(UTC)
        assert scan(db, tenant, platform, "fixture-model", now) == 1
        assert scan(db, tenant, platform, "fixture-model", now) == 0
        db.scalar(
            text("SELECT set_config('geo.tenant_id',:id,true)"), {"id": str(other)}
        )
        assert claim(db, tenant, platform, now) is None
        db.scalar(
            text("SELECT set_config('geo.tenant_id',:id,true)"), {"id": str(tenant)}
        )
        first = claim(db, tenant, platform, now)
        assert first and first["attempt"] == 1
        timeout = now + timedelta(minutes=6)
        assert claim(db, tenant, platform, timeout) is None
        second = claim(db, tenant, platform, timeout + timedelta(minutes=2))
        assert second and second["job_id"] == first["job_id"] and second["attempt"] == 2
        assert not complete(
            db, tenant, platform, first["job_id"], 1, timeout, "fixture:evidence"
        )
        assert complete(
            db,
            tenant,
            platform,
            second["job_id"],
            2,
            timeout + timedelta(minutes=2),
            "fixture:evidence",
        )
        assert (
            db.scalar(
                text(
                    "SELECT count(*) FROM geo_core.strategy_review_jobs WHERE status='DONE'"
                )
            )
            == 1
        )
