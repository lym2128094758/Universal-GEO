from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from test_article_diagnosis import _import
from test_r3_audience_pipeline import AUDIENCE, SOURCE, decide
from test_wp11_plans import actor, build, review
from test_wp12_generation import enabled, post

from geo.application import generate_article
from geo.application.lifecycle_scheduler import tick
from geo.infrastructure.db.repos.strategy_review import (
    claim,
    complete,
    retry,
    signal_review,
)
from geo.infrastructure.llm.budget import tenant_connection

_ = actor


def policy(db, tenant, sequence, now, suspension=None):
    db.execute(
        text("""
        INSERT INTO geo_core.strategy_use_policies(
          tenant_id,strategy_id,strategy_version,platform_id,policy_version,
          valid_from,valid_until,recorded_at,last_verified_at,next_review_at,suspension_reason,source_reference
        )
        VALUES (:tenant,'STR_CORE_0014','1.0.0','deepseek',:seq,
          :now-interval '1 day',:now+interval '90 days',:now,:now,:now+interval '30 days',
          :suspension,'isolated test policy')
    """),
        {"tenant": tenant, "seq": sequence, "now": now, "suspension": suspension},
    )


def test_review_schedule_30_90_180_with_multiworker_recovery(wp04):
    tenant = wp04.tenants[0]
    t = datetime(2026, 12, 23, tzinfo=UTC)
    platform = "deepseek"
    with wp04.db.begin() as db:
        policy(db, tenant, 1, t)
    assert tick(wp04.db, tenant, platform, "model-1", t) == 0
    day30 = t + timedelta(days=30)
    with ThreadPoolExecutor(2) as pool:
        assert sorted(
            pool.map(
                lambda _: tick(wp04.db, tenant, platform, "model-1", day30), range(2)
            )
        ) == [0, 1]
    with tenant_connection(wp04.db, tenant) as db:
        item = claim(db, tenant, platform, day30)
        assert item["reason"] == "REVIEW_DUE"
        assert retry(db, tenant, platform, item["job_id"], 1, day30)
        assert claim(db, tenant, platform, day30) is None
        assert signal_review(
            db,
            tenant,
            platform,
            "STR_CORE_0014",
            "1.0.0",
            "EVIDENCE_REVOKED",
            "evidence-v2",
            day30,
        )
        assert not signal_review(
            db,
            tenant,
            platform,
            "STR_CORE_0014",
            "1.0.0",
            "EVIDENCE_REVOKED",
            "evidence-v2",
            day30,
        )
    day90 = t + timedelta(days=90)
    assert tick(wp04.db, tenant, platform, "model-1", day90) == 1
    with tenant_connection(wp04.db, tenant) as db:
        suspended = claim(db, tenant, platform, day90)
        assert suspended
    day180 = t + timedelta(days=180)
    with tenant_connection(wp04.db, tenant) as db:
        assert not complete(
            db,
            tenant,
            platform,
            suspended["job_id"],
            suspended["attempt"],
            day180,
            "expired",
        )
        claim(db, tenant, platform, day180)
        assert (
            db.scalar(
                text(
                    "SELECT count(*) FROM geo_core.strategy_review_jobs WHERE reason='EXPIRED_AUTHORIZATION'"
                )
            )
            == 1
        )


def test_suspension_for_new_and_inflight_generation_and_policy_recovery(
    wp04, actor, monkeypatch
):
    tenant = wp04.tenants[0]
    project = wp04.project()
    headers = actor(project)
    enabled(wp04, project)
    article = _import(wp04, project, "infra-suspension", SOURCE + AUDIENCE)
    report = decide(wp04, project, headers, article, "unsuspended")
    plan = build(wp04, report).json()
    assert review(wp04, report, plan, headers("approve", 1)).status_code == 200

    original_execute = generate_article.execute

    def during(*args, **kwargs):
        output = original_execute(*args, **kwargs)
        with wp04.db.begin() as db:
            policy(db, tenant, 1, datetime.now(UTC), "EMERGENCY_SUSPENSION")
        return output

    monkeypatch.setattr(generate_article, "execute", during)
    attempt = post(wp04, report, plan, headers("during"))
    assert (
        attempt.status_code == 409
        and attempt.json()["code"] == "ERR_PLAN_STRATEGY_STALE"
    ), attempt.json()
    with wp04.db.connect() as db:
        assert not db.scalar(
            text(
                "SELECT count(*) FROM geo_core.article_versions WHERE origin_type='system_generated'"
            )
        )
    assert post(wp04, report, plan, headers("suspended-approved")).status_code == 409
    held = decide(wp04, project, headers, article, "held")
    assert not held["selected_strategies"]
    assert "EMERGENCY_SUSPENSION" in held["rejection_reasons"]["STR_CORE_0014"]

    monkeypatch.setattr(generate_article, "execute", original_execute)
    with wp04.db.begin() as db:
        policy(db, tenant, 2, datetime.now(UTC))
    resumed = decide(wp04, project, headers, article, "resumed")
    assert resumed["selected_strategies"] == ["STR_CORE_0014"]
