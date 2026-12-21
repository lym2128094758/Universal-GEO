"""Integration tests using a fresh database on an explicitly configured test server."""

from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError, ProgrammingError

from geo.api.main import app
from geo.domain.state_machines import StrategyLifecycle
from geo.infrastructure.db.strategy_transitions import (
    StrategyTransitionRequest,
    apply_strategy_transition,
)

TABLES = {
    "tenants",
    "client_materials",
    "content_portfolios",
    "source_articles",
    "article_versions",
    "factual_claims",
    "geo_strategies",
    "controlled_experiments",
}


def test_migration_round_trip_and_health(db: Engine) -> None:
    config = Config("alembic.ini")
    client = TestClient(app)
    assert client.get("/system/health").status_code == 503
    command.upgrade(config, "0004_wp03_acceptance")
    assert client.get("/system/health").status_code == 200
    with db.connect() as connection:
        rows = connection.scalars(
            text(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'geo_core' "
                "AND tablename NOT IN ('ai_responses_default','strategy_transition_evidence')"
            )
        )
        actual = set(rows)
        assert len(actual) == 40
        assert TABLES <= actual
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
            "0004_wp03_acceptance"
        )
        assert (
            connection.scalar(text("SELECT '[1,0]'::halfvec <-> '[0,0]'::halfvec")) == 1
        )
        states = connection.scalars(
            text("SELECT unnest(enum_range(NULL::geo_core.strategy_lifecycle_enum))")
        ).all()
        assert states == [state.value for state in StrategyLifecycle]
        assert connection.scalar(
            text(
                "SELECT to_regclass('geo_core.strategy_transition_evidence') IS NOT NULL"
            )
        )
    command.downgrade(config, "0001_core_foundation")
    assert client.get("/system/health").status_code == 503
    with db.connect() as connection:
        assert (
            set(
                connection.scalars(
                    text(
                        "SELECT tablename FROM pg_tables WHERE schemaname = 'geo_core'"
                    )
                )
            )
            == TABLES
        )
    command.upgrade(config, "0004_wp03_acceptance")
    command.downgrade(config, "base")
    assert client.get("/system/health").status_code == 503
    command.upgrade(config, "0004_wp03_acceptance")
    assert client.get("/system/health").status_code == 200


def test_core_crud_and_constraints(db: Engine) -> None:
    command.upgrade(Config("alembic.ini"), "head")
    with db.begin() as connection:
        run = connection.exec_driver_sql

        def scalar(sql: str, *params: object) -> object:
            return run(sql, params).scalar_one()

        tenant = scalar(
            "INSERT INTO geo_core.tenants (tenant_name) VALUES ('fixture') RETURNING tenant_id"
        )
        portfolio = scalar(
            """INSERT INTO geo_core.content_portfolios (tenant_id, domain, portfolio_name)
            VALUES (%s, 'fixture', 'fixture') RETURNING portfolio_id""",
            tenant,
        )
        article = scalar(
            """INSERT INTO geo_core.source_articles
            (tenant_id, portfolio_id, title, raw_body_uri, raw_html_uri, content_sha256)
            VALUES (%s, %s, 'fixture', 'fixture:raw', 'fixture:html', repeat('a',64))
            RETURNING source_article_id""",
            tenant,
            portfolio,
        )
        original = scalar(
            """INSERT INTO geo_core.article_versions
            (tenant_id, source_article_id, origin_type, content_markdown)
            VALUES (%s, %s, 'human_original', 'fixture') RETURNING version_id""",
            tenant,
            article,
        )
        assert (
            scalar(
                """INSERT INTO geo_core.article_versions
            (tenant_id, source_article_id, parent_version_id, origin_type, version_num, content_markdown)
            VALUES (%s, %s, %s, 'system_generated', 1, 'fixture') RETURNING parent_version_id""",
                tenant,
                article,
                original,
            )
            == original
        )
        with pytest.raises(IntegrityError), connection.begin_nested():
            run("UPDATE geo_core.article_versions SET content_markdown = 'changed'")

        def material(zone: str, digest: str) -> object:
            return scalar(
                """INSERT INTO geo_core.client_materials
                (tenant_id, zone_type, source_tier, raw_object_uri, sha256_hash)
                VALUES (%s, %s, 'A', 'fixture:material', repeat(%s,64)) RETURNING material_id""",
                tenant,
                zone,
                digest,
            )

        def claim(source: object, claim_id: object) -> None:
            run(
                """INSERT INTO geo_core.factual_claims
                (claim_id, tenant_id, source_material_id, entity_key, claim_text, source_tier, valid_period)
                VALUES (%s, %s, %s, 'fixture', 'fixture', 'A', tstzrange(now(), NULL, '[)'))""",
                (claim_id, tenant, source),
            )

        fact = material("fact", "b")
        marketing = material("marketing", "c")
        claim_id = uuid4()
        claim(fact, claim_id)
        for source, identity in (
            (fact, claim_id),
            (marketing, uuid4()),
            (original, uuid4()),
        ):
            with pytest.raises(IntegrityError), connection.begin_nested():
                claim(source, identity)

        assert (
            scalar(
                """INSERT INTO geo_core.geo_strategies
            (strategy_id, strategy_version, strategy_name, dsl_payload)
            VALUES ('fixture', '1.0.0', 'fixture', '{}') RETURNING lifecycle_status"""
            )
            == "S2_CANDIDATE_DSL"
        )
        with pytest.raises(IntegrityError), connection.begin_nested():
            run("UPDATE geo_core.geo_strategies SET dsl_payload = '{\"changed\":true}'")

        experiment = scalar(
            """INSERT INTO geo_core.controlled_experiments
            (tenant_id, design_type, prereg_config_jsonb, cluster_unit_key, sample_size_assumptions)
            VALUES (%s, 'matched_pair_rct', '{}', 'root_family_id', '{}') RETURNING experiment_id""",
            tenant,
        )
        assert (
            scalar(
                "UPDATE geo_core.controlled_experiments SET preregistration_hash = repeat('d',64) "
                "WHERE experiment_id = %s RETURNING length(preregistration_hash)",
                experiment,
            )
            == 64
        )
        run(
            "DELETE FROM geo_core.controlled_experiments WHERE experiment_id = %s",
            (experiment,),
        )
        assert scalar("SELECT count(*) FROM geo_core.controlled_experiments") == 0

        run("SET LOCAL ROLE pg_read_all_data")
        assert scalar("SELECT count(*) FROM geo_core.content_portfolios") == 0
        scalar("SELECT set_config('geo.tenant_id', %s, true)", str(uuid4()))
        assert scalar("SELECT count(*) FROM geo_core.content_portfolios") == 0
        scalar("SELECT set_config('geo.tenant_id', %s, true)", str(tenant))
        assert scalar("SELECT count(*) FROM geo_core.content_portfolios") == 1


@pytest.mark.parametrize(
    ("target", "evidence_case", "expected_error"),
    [
        ("S4_OFFLINE_L1", "valid", None),
        ("S6_LIVE_RCT_L3", "valid", "ERR_ILLEGAL_STRATEGY_TRANSITION"),
        ("S4_OFFLINE_L1", "missing", "ERR_TRANSITION_EVIDENCE_MISSING"),
        ("S4_OFFLINE_L1", "insufficient", "ERR_TRANSITION_EVIDENCE_INSUFFICIENT"),
        ("S4_OFFLINE_L1", "external", "ERR_TRANSITION_EVIDENCE_MISMATCH"),
        ("S4_OFFLINE_L1", "version_mismatch", "ERR_TRANSITION_EVIDENCE_MISMATCH"),
        ("UNKNOWN", "missing", "ERR_UNKNOWN_STRATEGY_STATUS"),
    ],
)
def test_strategy_transition_outcome_is_audited(
    db: Engine, target: str, evidence_case: str, expected_error: str | None
) -> None:
    command.upgrade(Config("alembic.ini"), "head")
    initial_status = "S3_NOVELTY_AUDIT"
    with db.begin() as connection:
        run = connection.exec_driver_sql
        run(
            "INSERT INTO geo_core.geo_strategies "
            "(strategy_id, strategy_version, strategy_name, dsl_payload, lifecycle_status) "
            "VALUES ('fixture','1.0.0','fixture','{}',%s)",
            (initial_status,),
        )
        experiment_id = run(
            """INSERT INTO geo_core.controlled_experiments
            (design_type, prereg_config_jsonb, cluster_unit_key, sample_size_assumptions, attribution_status)
            VALUES ('matched_pair_rct', jsonb_build_object(
              'experiment_version', %s::text, 'evidence_origin', %s::text,
              'treatment_strategy_id','fixture','treatment_version','1.0.0','experiment_level','L1'
            ), 'root_family_id', '{}', 'VERIFIED') RETURNING experiment_id""",
            (
                "2.0" if evidence_case == "version_mismatch" else "1.0",
                "external" if evidence_case == "external" else "project",
            ),
        ).scalar_one()
        evidence_id = None
        approval_id = uuid4()
        if evidence_case != "missing":
            evidence_id = run(
                """INSERT INTO geo_core.strategy_transition_evidence
                (strategy_id, strategy_version, old_status, new_status, evidence_level,
                 l1_experiment_id, experiment_versions, approval_id, approver_id, evidence_uri)
                VALUES ('fixture','1.0.0',%s,'S4_OFFLINE_L1','E2',%s,'{"L1":"1.0"}',
                        %s,'fixture-reviewer','fixture:evidence') RETURNING evidence_id""",
                (
                    initial_status,
                    None if evidence_case == "insufficient" else experiment_id,
                    approval_id,
                ),
            ).scalar_one()

    trace_id = uuid4()
    result = apply_strategy_transition(
        db,
        StrategyTransitionRequest(
            "fixture", "1.0.0", target, "fixture-operator", trace_id, evidence_id
        ),
    )
    assert result.error_code == expected_error
    assert result.applied is (expected_error is None)

    with db.begin() as connection:
        run = connection.exec_driver_sql
        row = run(
            "SELECT trace_id, actor_id, created_at, detail_jsonb FROM geo_core.audit_logs WHERE log_id=%s",
            (result.audit_id,),
        ).one()
        assert row.trace_id == trace_id
        assert row.actor_id == "fixture-operator"
        assert row.created_at.utcoffset() is not None
        assert row.detail_jsonb["strategy_id"] == "fixture"
        assert row.detail_jsonb["strategy_version"] == "1.0.0"
        assert row.detail_jsonb["old_status"] == initial_status
        assert row.detail_jsonb["new_status"] == target
        assert row.detail_jsonb["error_code"] == expected_error
        assert row.detail_jsonb["outcome"] == (
            "APPLIED" if result.applied else "REJECTED"
        )
        if evidence_id:
            assert row.detail_jsonb["approval"]["approval_id"] == str(approval_id)
            assert row.detail_jsonb["evidence_level"] == "E2"
        if evidence_case not in {"missing", "insufficient"}:
            assert row.detail_jsonb["experiments"]["L1"]["experiment_id"] == str(
                experiment_id
            )
            assert row.detail_jsonb["experiments"]["L1"]["experiment_version"] == "1.0"
        assert run(
            "SELECT lifecycle_status FROM geo_core.geo_strategies WHERE strategy_id='fixture'"
        ).scalar_one() == (target if result.applied else initial_status)
        with pytest.raises(IntegrityError), connection.begin_nested():
            run("DELETE FROM geo_core.audit_logs WHERE log_id=%s", (result.audit_id,))
        with pytest.raises(IntegrityError), connection.begin_nested():
            run("UPDATE geo_core.geo_strategies SET lifecycle_status = 'S8_PRODUCTION'")
        run("SET LOCAL ROLE role_prod_app")
        with pytest.raises(ProgrammingError), connection.begin_nested():
            run("SELECT * FROM geo_core.strategy_transition_evidence")
        with pytest.raises(ProgrammingError), connection.begin_nested():
            run("UPDATE geo_core.geo_strategies SET lifecycle_status = 'S8_PRODUCTION'")
