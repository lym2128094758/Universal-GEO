from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from geo.application.article_diagnosis import decision_now
from geo.features.manifest import manifest
from geo.features.pit import dynamic_evidence
from geo.features.scope import Computation, FeatureScope
from geo.infrastructure.db.repos.failure_evidence import (
    SettledObservation,
    failure_rate_30d,
)
from geo.infrastructure.db.repos.feature_pit import (
    read_scoped_feature,
    write_scoped_feature,
)


def _article(wp04, project, body, **fields):
    response = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(project, content=body, **fields),
        headers=wp04.headers(body),
    )
    assert response.status_code == 201, response.json()
    return response.json()["article"]


def _diagnose(wp04, project, article):
    response = wp04.client.post(
        f"/articles/{article['source_article_id']}/diagnose",
        json={
            "project_id": project["project_id"],
            "article_version_id": article["version_id"],
        },
        headers=wp04.headers("scope-" + article["version_id"]),
    )
    assert response.status_code == 200, response.json()
    return response.json()


def _entry(value, version="frozen-test-1"):
    return {"value": value, "status": "AVAILABLE", "extractor_version": version}


def _query_scope(project_id, **changes):
    return FeatureScope(
        **(
            {
                "kind": "QUERY_PLATFORM",
                "project_id": project_id,
                "query_id": uuid4(),
                "query_version": "v1",
                "platform_id": "deepseek",
                "surface_type": "consumer_web",
                "model_snapshot_id": "fixture-ranker-a",
            }
            | changes
        )
    )


def test_pit_30d_uses_event_settlement_and_availability(wp04, knowledge):
    project = UUID(wp04.project()["project_id"])
    tenant = wp04.tenants[0]
    scope = FeatureScope(
        kind="STRATEGY_CONTEXT",
        project_id=project,
        strategy_id="STR_CORE_0001",
        strategy_version="1",
        platform_id="deepseek",
        surface_type="consumer_web",
    )
    with knowledge() as service:
        cutoff = decision_now(service.db)

        def observation(age, failed, **changes):
            event = cutoff - age
            return SettledObservation(
                **(
                    {
                        "observation_id": uuid4(),
                        "tenant_id": tenant,
                        "project_id": project,
                        "strategy_id": scope.strategy_id,
                        "strategy_version": scope.strategy_version,
                        "platform_id": scope.platform_id,
                        "surface_type": scope.surface_type,
                        "occurred_at": event,
                        "available_at": event,
                        "settled_at": event,
                        "guardrail_failed": failed,
                        "eligible": True,
                    }
                    | changes
                )
            )

        recent = [observation(timedelta(days=30), True)]
        recent.extend(observation(timedelta(days=i), False) for i in range(9))
        old = [observation(timedelta(days=31), i < 45) for i in range(90)]
        exceptions = [
            observation(timedelta(days=30, microseconds=1), True),
            observation(
                timedelta(days=1), True, available_at=cutoff + timedelta(microseconds=1)
            ),
            observation(
                timedelta(days=1), True, settled_at=cutoff + timedelta(seconds=1)
            ),
            observation(timedelta(days=1), True, settled_at=None),
            observation(timedelta(days=1), True, strategy_version="2"),
            observation(timedelta(days=1), True, eligible=False),
            observation(timedelta(days=1), None),
            observation(timedelta(days=1), True, tenant_id=wp04.tenants[1]),
            observation(timedelta(microseconds=-1), True),
        ]
        assert (
            failure_rate_30d(service.db, old + exceptions, tenant, scope, cutoff)
            is None
        )
        raw = failure_rate_30d(
            service.db, recent + old + exceptions, tenant, scope, cutoff
        )
        assert raw == 0.10
        terms = dict.fromkeys(manifest()["features"][-1]["components"], 0.5)
        del terms["neg_fail_rate_30d"]
        terms["fail_rate_30d"] = raw
        assert dynamic_evidence(terms, cutoff, cutoff)["neg_fail_rate_30d"] == -0.10


def test_scoped_writes_isolate_query_platform_model_and_article_version(
    wp04, knowledge
):
    project = wp04.project()
    pid = UUID(project["project_id"])
    first = _article(wp04, project, "original")
    second = _article(
        wp04,
        project,
        "revised",
        article_id=first["source_article_id"],
        parent_version_id=first["version_id"],
    )
    prior, later = [_diagnose(wp04, project, article) for article in (first, second)]
    old_version, new_version = (UUID(item["version_id"]) for item in (first, second))
    base = _query_scope(pid)
    computation = Computation(
        method="neural", device="cpu", validation="quality_validated", mode="PRODUCTION"
    )
    alternatives = [
        (prior, base, 0.1, old_version),
        (prior, base.model_copy(update={"query_id": uuid4()}), 0.2, old_version),
        (prior, base.model_copy(update={"platform_id": "gemini"}), 0.3, old_version),
        (
            prior,
            base.model_copy(update={"model_snapshot_id": "fixture-ranker-b"}),
            0.4,
            old_version,
        ),
        (later, base, 0.5, new_version),
    ]

    def write(item):
        report, scope, value, _ = item
        from datetime import datetime

        with knowledge() as service:
            write_scoped_feature(
                service.db,
                UUID(report["diagnosis_id"]),
                "F_QRY_02",
                _entry(value),
                scope,
                computation,
                available_at=datetime.fromisoformat(report["decided_at"]),
            )

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(write, alternatives))
    with knowledge() as service:
        now = decision_now(service.db)

        def read(version, scope, **options):
            return read_scoped_feature(
                service.db,
                **(
                    {
                        "tenant_id": wp04.tenants[0],
                        "article_version_id": version,
                        "feature_id": "F_QRY_02",
                        "feature_version": "frozen-test-1",
                        "scope": scope,
                        "computation": computation,
                        "decided_at": now,
                    }
                    | options
                ),
            )

        for report, scope, expected, version in alternatives:
            row = read(version, scope)
            assert row["numeric_value"] == expected
            assert row["scope_key"]
            from datetime import datetime

            assert (
                read(
                    version,
                    scope,
                    decided_at=datetime.fromisoformat(report["decided_at"]),
                )
                is None
            )
        assert read(old_version, base, feature_version="other") is None
        assert read(old_version, base, tenant_id=wp04.tenants[1]) is None

    with wp04.db.begin() as db:
        db.execute(
            text(
                "UPDATE geo_core.feature_registry SET status='SHADOW_BACKFILL' WHERE feature_id='F_QRY_02'"
            )
        )
    with knowledge() as service:
        options = {
            "tenant_id": wp04.tenants[0],
            "article_version_id": old_version,
            "feature_id": "F_QRY_02",
            "feature_version": "frozen-test-1",
            "scope": base,
            "computation": computation,
            "decided_at": decision_now(service.db),
        }
        assert read_scoped_feature(service.db, **options) is None
        assert (
            read_scoped_feature(service.db, research=True, **options)["numeric_value"]
            == 0.1
        )


def test_evidence_atomic_scalar_storage(wp04, knowledge):
    from datetime import datetime

    project = wp04.project()
    article = _article(wp04, project, "evidence")
    snapshot = _diagnose(wp04, project, article)
    diagnosis = UUID(snapshot["diagnosis_id"])
    cutoff = datetime.fromisoformat(snapshot["decided_at"])
    scope = FeatureScope(
        kind="STRATEGY_CONTEXT",
        project_id=UUID(project["project_id"]),
        strategy_id="STR_CORE_0001",
        strategy_version="1",
        platform_id="deepseek",
        surface_type="consumer_web",
    )
    next_scope = scope.model_copy(update={"strategy_version": "2"})
    mode = Computation(
        method="deterministic_rule",
        device="cpu",
        validation="contract_verified",
        mode="PRODUCTION",
    )
    values = dict.fromkeys(manifest()["features"][-1]["components"], 0.7) | {
        "neg_fail_rate_30d": -0.1
    }
    with knowledge() as service:
        with pytest.raises(IntegrityError), service.db.begin_nested():
            write_scoped_feature(
                service.db,
                diagnosis,
                "F_EV_DIR",
                _entry(values),
                scope,
                mode,
                available_at=cutoff,
            )
            service.db.execute(
                text("""
                INSERT INTO geo_core.feature_values(feature_id,source_article_id,root_family_id,
                    feature_version,as_of_ts,tenant_id,diagnosis_id,value_jsonb,availability,
                    scope,article_version_id,manifest_version,available_at,provenance)
                SELECT feature_id,source_article_id,root_family_id,feature_version,as_of_ts,
                    tenant_id,diagnosis_id,'{"value":{"neg_fail_rate_30d":-0.1}}'::jsonb,availability,
                    jsonb_set(scope,'{strategy_version}','"2"'),article_version_id,manifest_version,available_at,provenance
                FROM geo_core.feature_values WHERE feature_id='F_EV_DIR' AND scope IS NOT NULL
            """)
            )
        assert (
            service.db.scalar(
                text(
                    "SELECT count(*) FROM geo_core.feature_values WHERE f_ev_dir_04 IS NOT NULL"
                )
            )
            == 0
        )
        write_scoped_feature(
            service.db,
            diagnosis,
            "F_EV_DIR",
            _entry(values),
            scope,
            mode,
            available_at=cutoff,
        )
        write_scoped_feature(
            service.db,
            diagnosis,
            "F_EV_DIR",
            _entry(values | {"recency_decay": 0.9}),
            next_scope,
            mode,
            available_at=cutoff,
        )
        read_args = {
            "tenant_id": wp04.tenants[0],
            "article_version_id": UUID(article["version_id"]),
            "feature_id": "F_EV_DIR",
            "feature_version": "frozen-test-1",
            "computation": mode,
            "decided_at": decision_now(service.db),
        }
        first = read_scoped_feature(service.db, scope=scope, **read_args)
        second = read_scoped_feature(service.db, scope=next_scope, **read_args)
        assert first["value_jsonb"]["value"] == values
        assert [first[f"f_ev_dir_{i:02}"] for i in range(1, 5)] == [0.7, 0.7, 0.7, -0.1]
        assert [first[f"f_ev_ctx_{i:02}"] for i in range(1, 9)] == [0.7] * 8
        assert second["f_ev_ctx_04"] == 0.9


def test_scope_migration_keeps_unknown_history(db):
    config = Config("alembic.ini")
    command.upgrade(config, "0010_wp08_diagnosis")
    with db.begin() as c:
        c.execute(
            text("""
            WITH tenant AS (INSERT INTO geo_core.tenants(tenant_name) VALUES ('fixture') RETURNING tenant_id),
            article AS (
              INSERT INTO geo_core.source_articles(tenant_id,root_family_id,title,raw_body_uri,raw_html_uri,content_sha256)
              SELECT tenant_id,gen_random_uuid(),'fixture','fixture:body','fixture:html',repeat('a',64) FROM tenant
              RETURNING source_article_id,root_family_id
            )
            INSERT INTO geo_core.feature_values(feature_id,source_article_id,root_family_id,feature_version,as_of_ts,numeric_value)
            SELECT 'F_ART_08',source_article_id,root_family_id,'legacy-fixture',clock_timestamp(),1 FROM article
        """)
        )
    command.upgrade(config, "head")
    with db.connect() as c:
        assert c.execute(
            text(
                "SELECT scope_key,available_at,numeric_value FROM geo_core.feature_values"
            )
        ).one() == (None, None, 1)
    command.downgrade(config, "0010_wp08_diagnosis")
    command.upgrade(config, "head")


def test_cpu_neural_is_separate_from_fallback_and_mock():
    actual = Computation(method="neural", device="cpu", validation="smoke_tested")
    fixture = Computation(
        method="mock", device="cpu", validation="unverified", mode="EXPERIMENT"
    )
    fallback = Computation(
        method="heuristic",
        device="cpu",
        validation="contract_verified",
        is_fallback=True,
        fallback_reason="model unavailable",
    )
    for mode in (actual, fixture, fallback):
        with pytest.raises(ValidationError):
            Computation.model_validate(mode.model_dump() | {"mode": "PRODUCTION"})
    assert not actual.is_fallback and actual.method != fixture.method
