import json
import os
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from geo.application.article_diagnosis import decision_now
from geo.application.content_errors import ContentError
from geo.application.strategy_candidates import (
    CandidateContext,
    FeatureRead,
    evaluate_catalog,
    load_signals,
)
from geo.features.scope import Computation, FeatureScope
from geo.infrastructure.db.repos.strategy_repo import (
    project_approvals,
    read_graph,
    read_policy,
    register_seed,
)
from geo.infrastructure.db.strategy_transitions import (
    StrategyTransitionRequest,
    apply_strategy_transition,
)
from geo.strategies.loader import load_seed
from geo.strategies.predicates import Signal


def test_registry_api_and_concurrent_seed_replay(wp04, knowledge):
    bundle = load_seed()

    def run(_):
        with wp04.db.begin() as db:
            register_seed(db, bundle)

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run, range(2)))
    with knowledge() as service:
        ids = (
            service.db.execute(
                text("SELECT operation_id FROM geo_core.strategy_operations")
            )
            .scalars()
            .all()
        )
        assert set(ids) == bundle.operations.keys()
        assert len(ids) == 62
        assert read_graph(service.db).stable_order() == bundle.graph.stable_order()
    response = wp04.client.get("/strategies", headers=wp04.headers())
    assert response.status_code == 200, response.json()
    rows = response.json()["strategies"]
    assert {row["strategy_id"] for row in rows} == bundle.cards.keys()
    assert {row["lifecycle_status"] for row in rows} == {"S2_CANDIDATE_DSL"}
    assert all(not row["research_evidence"]["project_effect_verified"] for row in rows)
    detail = wp04.client.get("/strategies/STR_18", headers=wp04.headers()).json()
    assert detail["strategy_id"] == "STR_CORE_0018"
    assert [op["operation_id"] for op in detail["operations"]] == [
        "OP_18A",
        "OP_18B",
        "OP_18C",
    ]
    assert (
        wp04.client.get("/strategies/invalid", headers=wp04.headers()).status_code
        == 422
    )
    assert (
        wp04.client.get("/strategies/STR_CORE_9999", headers=wp04.headers()).status_code
        == 404
    )
    assert wp04.client.get("/strategies").status_code == 403

    mutated = deepcopy(bundle)
    mutated.cards["STR_CORE_0001"]["definition"]["name"] = "同版本试图覆盖"
    with (
        pytest.raises(ValueError, match="Version already registered"),
        wp04.db.begin() as db,
    ):
        register_seed(db, mutated)
    with (
        pytest.raises(IntegrityError, match="require a new version"),
        wp04.db.begin() as db,
    ):
        db.execute(
            text(
                "UPDATE geo_core.geo_strategies SET strategy_name='different' WHERE strategy_id='STR_CORE_0001'"
            )
        )


def _diagnose(wp04, project, key, article_body):
    imported = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(project, content=article_body),
        headers=wp04.headers(f"import-{key}"),
    )
    assert imported.status_code == 201, imported.json()
    article = imported.json()["article"]
    response = wp04.client.post(
        f"/articles/{article['source_article_id']}/diagnose",
        json={
            "article_version_id": article["version_id"],
            "project_id": project["project_id"],
        },
        headers=wp04.headers(f"diagnose-{key}"),
    )
    assert response.status_code == 200, response.json()
    return response.json()


def test_wp08_reads_and_four_demo_cases(wp04, knowledge):
    project = wp04.project()
    pid = UUID(project["project_id"])
    summary = _diagnose(
        wp04, project, "summary", "课程采用直播，提供练习与复习材料。" * 190
    )
    pricing = _diagnose(
        wp04, project, "price", "虚构星河学院课程售价3000元，包含120课时。"
    )
    scope = FeatureScope(kind="ARTICLE_VERSION", project_id=pid)
    method = Computation(
        method="heuristic", device="cpu", validation="contract_verified"
    )
    reads = (FeatureRead("x_art.F_ART_07", "wp08-1", scope, method),)
    with knowledge() as service:
        db = service.db
        now = decision_now(db)
        strategy_scope = FeatureScope(
            kind="STRATEGY_CONTEXT",
            project_id=pid,
            strategy_id="STR_CORE_0001",
            strategy_version="1.0.0",
            platform_id="deepseek",
            surface_type="consumer_web",
        )
        context = CandidateContext(
            wp04.tenants[0],
            pid,
            UUID(pricing["article_version_id"]),
            "deepseek",
            None,
            now,
            research=True,
        )
        with pytest.raises(ValueError, match="same scoped snapshot"):
            load_signals(
                db,
                context,
                (
                    FeatureRead(
                        "e_dir.neg_fail_rate_30d", "wp08-1", strategy_scope, method
                    ),
                    FeatureRead(
                        "e_ctx.ci_width",
                        "wp08-1",
                        strategy_scope.model_copy(update={"strategy_version": "2.0.0"}),
                        method,
                    ),
                ),
                {},
            )

        def run(source, key, read, trusted, *, cutoff=now):
            context = CandidateContext(
                wp04.tenants[0],
                pid,
                UUID(source["article_version_id"]),
                "deepseek",
                None,
                cutoff,
                research=True,
                edits_safe=True,
            )
            result = evaluate_catalog(db, context, read, trusted, (key,))
            assert len(result) == 1
            return result[0]

        summary_context = {
            "ctx.has_structured_summary": Signal(False),
            "ctx.high_traffic": Signal(False),
            "ctx.protected_lead": Signal(False),
        }
        good = run(summary, "STR_CORE_0002", (), summary_context)
        assert good["offline_candidate"] and good["recalled"]
        assert (
            not good["production_execution"]
            and good["input_features"]["ctx.char_count"]["value"] > 2500
        )
        price = run(pricing, "STR_CORE_0008", reads, {"ctx.has_price": Signal(True)})
        assert price["recalled"] and price["action_hint"] == "REQUEST_MISSING_FACTS"
        assert price["input_features"]["x_art.F_ART_07"]["value"] == 0
        assert price["input_features"]["x_art.F_ART_07"]["feature_version"] == "wp08-1"
        unknown = run(
            pricing,
            "STR_CORE_0008",
            (FeatureRead("x_art.F_ART_07", "future-version", scope, method),),
            {"ctx.has_price": Signal(True)},
        )
        assert unknown["required_result"] == "UNKNOWN" and not unknown["recalled"]
        assert (
            unknown["input_features"]["x_art.F_ART_07"]["reason"]
            == "NO_VISIBLE_VERSIONED_FEATURE"
        )
        historical = run(
            pricing,
            "STR_CORE_0008",
            reads,
            {"ctx.has_price": Signal(True)},
            cutoff=datetime.fromisoformat(pricing["decided_at"]),
        )
        assert historical["required_result"] == "UNKNOWN"
        assert (
            historical["input_features"]["x_art.F_ART_07"]["reason"]
            == "NO_VISIBLE_VERSIONED_FEATURE"
        )

    with wp04.db.begin() as db:
        db.execute(
            text("""
            INSERT INTO geo_core.strategy_use_policies(tenant_id,strategy_id,strategy_version,platform_id,policy_version,
              valid_from,valid_until,review_required,suspension_reason,source_reference)
            VALUES (:tenant,'STR_CORE_0002','1.0.0','deepseek',1,
               clock_timestamp()-interval '10 days',clock_timestamp()-interval '1 day',TRUE,'EMERGENCY_SUSPENSION','fixture')
        """),
            {"tenant": wp04.tenants[0]},
        )
    with knowledge() as service:
        ctx = CandidateContext(
            wp04.tenants[0],
            pid,
            UUID(summary["article_version_id"]),
            "deepseek",
            None,
            decision_now(service.db),
            research=True,
            edits_safe=True,
        )
        expired = evaluate_catalog(
            service.db, ctx, (), summary_context, ("STR_CORE_0002",)
        )[0]
        assert (
            expired["recalled"]
            and not expired["offline_candidate"]
            and not expired["production_execution"]
        )
        assert {"EXPIRED_AUTHORIZATION", "REVIEW_DUE", "EMERGENCY_SUSPENSION"} <= set(
            expired["production_reasons"]
        )
        assert (
            read_policy(
                service.db,
                wp04.tenants[0],
                "STR_CORE_0002",
                "1.0.0",
                "gemini",
                ctx.decided_at,
            )
            is None
        )
    with knowledge(tenant=1) as service:
        assert (
            read_policy(
                service.db,
                wp04.tenants[0],
                "STR_CORE_0002",
                "1.0.0",
                "deepseek",
                decision_now(service.db),
            )
            is None
        )
        with pytest.raises(ContentError):
            evaluate_catalog(service.db, ctx, (), summary_context)
    if folder := os.environ.get("GEO_WP09_DEMO_DIR"):
        path = Path(folder)
        path.mkdir(parents=True, exist_ok=True)
        (path / "WP09四案例_Mock.json").write_text(
            json.dumps(
                {
                    "summary": good,
                    "missing_sources": price,
                    "not_unknown": unknown,
                    "expired": expired,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )


def test_existing_transition_guard_and_research_isolation(wp04, knowledge):
    key = "STR_CORE_0001"
    for target, error in (
        ("S8_PRODUCTION", "ERR_ILLEGAL_STRATEGY_TRANSITION"),
        ("S3_NOVELTY_AUDIT", "ERR_TRANSITION_EVIDENCE_MISSING"),
    ):
        result = apply_strategy_transition(
            wp04.db,
            StrategyTransitionRequest(key, "1.0.0", target, "fixture", uuid4(), None),
        )
        assert not result.applied and result.error_code == error
    with knowledge() as service:
        assert not project_approvals(service.db, "deepseek", decision_now(service.db))
    with wp04.db.begin() as db:
        rows = db.execute(
            text("""
            SELECT log_id,detail_jsonb->>'outcome' FROM geo_core.audit_logs
            WHERE target_entity=:id AND action_type='STRATEGY_TRANSITION'
        """),
            {"id": key},
        ).all()
        assert len(rows) == 2 and all(outcome == "REJECTED" for _, outcome in rows)
    with pytest.raises(IntegrityError, match="append-only"), wp04.db.begin() as db:
        db.execute(
            text("DELETE FROM geo_core.audit_logs WHERE log_id=:id"), {"id": rows[0][0]}
        )


def test_archived_strategy_reopens_only_with_approved_versioned_experiments(wp04):
    key = "STR_DISC_0099"
    with wp04.db.begin() as db:
        db.execute(
            text("""
            INSERT INTO geo_core.geo_strategies(strategy_id,strategy_version,strategy_name,dsl_payload,lifecycle_status)
            VALUES (:id,'1.0.0','虚构审批夹具','{}','S13_DORMANT_ARCHIVE')
        """),
            {"id": key},
        )
        experiment_ids = {}
        for level in ("L1", "L2"):
            experiment_ids[level] = db.scalar(
                text("""
                INSERT INTO geo_core.controlled_experiments(tenant_id,design_type,prereg_config_jsonb,
                  cluster_unit_key,sample_size_assumptions,attribution_status)
                VALUES (:tenant,'matched_pair_rct',CAST(:config AS jsonb),'root_family_id','{}','VERIFIED')
                RETURNING experiment_id
            """),
                {
                    "tenant": wp04.tenants[0],
                    "config": json.dumps(
                        {
                            "experiment_version": "fixture-v1",
                            "experiment_level": level,
                            "evidence_origin": "project",
                            "treatment_strategy_id": key,
                            "treatment_version": "1.0.0",
                        }
                    ),
                },
            )

        def approval(version):
            return db.scalar(
                text("""
                INSERT INTO geo_core.strategy_transition_evidence(strategy_id,strategy_version,old_status,new_status,
                  evidence_level,l1_experiment_id,l2_experiment_id,experiment_versions,approval_id,approver_id,evidence_uri)
                VALUES (:id,'1.0.0','S13_DORMANT_ARCHIVE','S5_SIM_RAG_L2','E2',:l1,:l2,CAST(:versions AS jsonb),
                  gen_random_uuid(),'fixture-reviewer','fixture:approval')
                RETURNING evidence_id
            """),
                {
                    "id": key,
                    "l1": experiment_ids["L1"],
                    "l2": experiment_ids["L2"],
                    "versions": json.dumps({"L1": "fixture-v1", "L2": version}),
                },
            )

        wrong, correct = approval("wrong"), approval("fixture-v1")
    target = "S5_SIM_RAG_L2"
    rejected = apply_strategy_transition(
        wp04.db,
        StrategyTransitionRequest(key, "1.0.0", target, "fixture", uuid4(), wrong),
    )
    assert rejected.error_code == "ERR_TRANSITION_EVIDENCE_MISMATCH"
    applied = apply_strategy_transition(
        wp04.db,
        StrategyTransitionRequest(key, "1.0.0", target, "fixture", uuid4(), correct),
    )
    assert applied.applied
    with wp04.db.connect() as db:
        assert (
            db.scalar(
                text(
                    "SELECT lifecycle_status FROM geo_core.geo_strategies WHERE strategy_id=:id"
                ),
                {"id": key},
            )
            == target
        )
        assert (
            db.scalar(
                text(
                    "SELECT detail_jsonb->>'outcome' FROM geo_core.audit_logs WHERE log_id=:id"
                ),
                {"id": applied.audit_id},
            )
            == "APPLIED"
        )


def test_wp09_migration_round_trip(db):
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "0012_wp09_registry")
    command.downgrade(cfg, "0011_wp08_feature_scope")
    with db.connect() as conn:
        assert (
            conn.scalar(text("SELECT to_regclass('geo_core.strategy_operations')"))
            is None
        )
        assert (
            conn.scalar(text("SELECT to_regclass('geo_core.feature_values')"))
            is not None
        )
    command.upgrade(cfg, "0012_wp09_registry")
    with db.connect() as conn:
        assert (
            conn.scalar(text("SELECT count(*) FROM geo_core.strategy_operations")) == 62
        )
