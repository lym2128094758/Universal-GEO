from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from geo.infrastructure.db.repos.strategy_repo import read_graph

LONG = "虚构星河学院的课程采用直播，学员可下载练习材料，报名记录由教务维护。" * 105
PRICE = (
    "虚构星河学院课程售价3000元。\n\n教务处提供咨询，课程安排详情请查阅年度课程说明。"
)


def snapshot(wp04, project, key, body):
    response = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(project, content=body),
        headers=wp04.headers("import-" + key),
    )
    assert response.status_code == 201, response.json()
    article = response.json()["article"]
    response = wp04.client.post(
        f"/articles/{article['source_article_id']}/diagnose",
        json={
            "article_version_id": article["version_id"],
            "project_id": project["project_id"],
        },
        headers=wp04.headers("diagnosis-" + key),
    )
    assert response.status_code == 200, response.json()
    return {
        "project_id": project["project_id"],
        "article_version_id": article["version_id"],
        "feature_snapshot_id": response.json()["diagnosis_id"],
    }


def submit(wp04, key, payload, *, tenant=0):
    response = wp04.client.post(
        "/optimization-runs", json=payload, headers=wp04.headers(key, tenant=tenant)
    )
    assert response.status_code == 202, response.json()
    run = response.json()["run_id"]
    result = wp04.client.get(
        f"/optimization-runs/{run}", headers=wp04.headers(tenant=tenant)
    )
    assert result.status_code == 200, result.json()
    data = result.json()
    assert data["exploration_prob"] is None
    assert (
        len(data["stages"]) == 14
        and not data["execution_eligible"]
        and not data["publication_eligible"]
    )
    return data


def test_wp10_isolated_round_trip(db):
    config = Config("alembic.ini")
    command.upgrade(config, "0013_wp10_decisions")
    command.downgrade(config, "0012_wp09_registry")
    command.upgrade(config, "0013_wp10_decisions")
    with db.connect() as connection:
        assert (
            connection.scalar(
                text("SELECT alembic_version.version_num FROM alembic_version")
            )
            == "0013_wp10_decisions"
        )
        assert connection.scalar(
            text(
                "SELECT relforcerowsecurity FROM pg_class WHERE oid='geo_core.decision_experiment_grants'::regclass"
            )
        )


def test_wp10_original_plan_then_get_explain_replay(wp04, knowledge):
    project = wp04.project()
    base = snapshot(wp04, project, "long", LONG)
    payload = base | {
        "simulation_context": {"has_structured_summary": False, "high_traffic": False}
    }
    decision = submit(wp04, "long", payload)
    assert (
        decision["action"] == "ADJUST_ORG"
        and "STR_CORE_0002" in decision["selected_strategies"]
    ), decision["unselected_strategies"]
    assert decision["planning_eligible"] and decision["solver_status"] == "OPTIMAL"
    rid = decision["decision_id"]
    replayed = wp04.client.post(
        f"/optimization-runs/{rid}/replay", headers=wp04.headers("replay")
    )
    assert replayed.status_code == 200 and replayed.json()["matches"], replayed.json()
    explanation = wp04.client.get(
        f"/optimization-runs/{rid}/explanation", headers=wp04.headers()
    )
    assert (
        explanation.status_code == 200
        and len(explanation.json()["candidate_strategy_pool"]) == 18
    )
    assert submit(wp04, "long", payload)["decision_id"] == rid
    assert (
        wp04.client.get(
            f"/optimization-runs/{rid}", headers=wp04.headers(tenant=1)
        ).status_code
        == 403
    )
    assert (
        wp04.client.post(
            "/optimization-runs", json=payload, headers=wp04.headers("other", tenant=1)
        ).status_code
        == 403
    )
    with knowledge() as service:
        assert (
            service.db.scalar(text("SELECT count(*) FROM geo_core.generation_runs"))
            == 1
        )
    with pytest.raises(IntegrityError, match="append-only"), wp04.db.begin() as db:
        db.execute(
            text(
                "UPDATE geo_core.generation_runs SET decision_action='NO_OP' WHERE run_id=:id"
            ),
            {"id": UUID(rid)},
        )


def test_wp10_fact_revisions_revocation_research_and_expiry(wp04, knowledge, reviews):
    from test_article_diagnosis import _confirm, _draft, _import, _reviewed_material

    project = wp04.project()
    refs = snapshot(wp04, project, "fact-route", PRICE)
    with knowledge() as service:
        count_query = text("SELECT count(*) FROM geo_core.factual_claims")
        assert service.db.scalar(count_query) == 0
    no_source = submit(wp04, "fact-missing", refs)
    assert no_source["action"] == "REQUEST_MISSING_FACTS"
    ledger = "星河学院课程价目原始公开台账。复核后星河学院课程价目更新。"
    imported = _import(wp04, project, "wp10-audit-ledger", ledger, "text")
    mid = _reviewed_material(wp04, reviews, project, imported)
    initial = _draft(
        wp04,
        reviews,
        project,
        mid,
        ledger,
        "星河学院课程价目原始公开台账。",
        "source_citation",
        "fixture-source-1",
    )
    pending = submit(wp04, "fact-pending", refs)
    assert pending["action"] == "REQUEST_MISSING_FACTS"
    first = _confirm(wp04, reviews, initial)
    original = submit(wp04, "fact-approved", refs)
    assert first["claim_id"] in original["authorized_fact_ids"], original[
        "unselected_strategies"
    ]
    second = _confirm(
        wp04,
        reviews,
        _draft(
            wp04,
            reviews,
            project,
            mid,
            ledger,
            "复核后星河学院课程价目更新。",
            "source_citation",
            "fixture-source-2",
            fact_series_id=first["fact_series_id"],
            corrects_claim_id=first["claim_id"],
        ),
    )
    next_run = submit(wp04, "fact-updated", refs)
    assert (
        second["claim_id"] in next_run["authorized_fact_ids"]
        and first["claim_id"] not in next_run["authorized_fact_ids"]
    )
    old = wp04.client.get(
        f"/optimization-runs/{original['decision_id']}", headers=wp04.headers()
    )
    assert (
        old.status_code == 200
        and first["claim_id"] in old.json()["authorized_fact_ids"]
    )
    with knowledge() as service:
        assert service.db.scalar(count_query) == 2
    revoke = wp04.client.post(
        f"/materials/{mid}/revoke",
        json={"reason": "虚构材料撤权"},
        headers=reviews("wp10-material-revoke"),
    )
    assert revoke.status_code == 200, revoke.json()
    assert (
        wp04.client.get(
            f"/optimization-runs/{original['decision_id']}", headers=wp04.headers()
        ).status_code
        == 409
    )
    assert submit(wp04, "fact-revoked", refs)["action"] == "REQUEST_MISSING_FACTS"

    source = "星河学院课程过去公开过有效名单，已过期。"
    expired = _import(wp04, project, "wp10-expired-ledger", source, "text")
    material_body = {
        "project_id": project["project_id"],
        "article_version_id": expired["version_id"],
        "zone_type": "fact",
        "corpus_zone": "fact",
        "source_tier": "B",
        "origin_ref": "fixture:expired",
        "tier_basis": "虚构过期证明",
        "allow_production_use": True,
    }
    result = wp04.client.post(
        "/materials", json=material_body, headers=reviews("wp10-expired-mat")
    )
    assert result.status_code == 201, result.json()
    _confirm(
        wp04,
        reviews,
        _draft(
            wp04,
            reviews,
            project,
            result.json()["material_id"],
            source,
            source,
            "source_citation",
            "fixture-expired",
            valid_from="2010-01-01T00:00:00Z",
            valid_to="2011-01-01T00:00:00Z",
        ),
    )
    assert submit(wp04, "fact-expired", refs)["action"] == "HOLD_PUBLISH"
    research = _import(
        wp04, project, "wp10-research-ledger", "星河学院研究稿声称有材料。", "text"
    )
    res = wp04.client.post(
        "/materials",
        json=material_body
        | {
            "article_version_id": research["version_id"],
            "zone_type": "marketing",
            "corpus_zone": "research",
            "allow_production_use": False,
            "origin_ref": "fixture:research",
        },
        headers=reviews("wp10-research-mat"),
    )
    assert res.status_code == 201, res.json()
    assertion = wp04.client.post(
        "/facts",
        json={
            "project_id": project["project_id"],
            "material_id": res.json()["material_id"],
            "subject": "星河学院",
            "attribute": "source_citation",
            "value": "不能使用的研究内容",
            "evidence_start": 0,
            "evidence_text": "星河学院研究稿声称有材料。",
            "valid_from": "2020-01-01T00:00:00Z",
        },
        headers=reviews("wp10-research-fact"),
    )
    assert assertion.status_code in (403, 409, 422), assertion.json()
    with knowledge() as service:
        assert service.db.scalar(count_query) == 3


def test_wp10_experiment_mode_and_future_inputs(wp04, knowledge):
    from uuid import uuid4

    project = wp04.project()
    article = snapshot(wp04, project, "grant", LONG)
    no_grant = submit(
        wp04,
        "no-grant",
        article
        | {
            "mode": "CONTROLLED_EXPERIMENT",
            "experiment_id": str(uuid4()),
            "experiment_version": "test-v1",
        },
    )
    assert no_grant["reason"] == "EXPERIMENT_APPROVAL_OR_PREREGISTRATION_MISSING"
    assert no_grant["experiment_id"] is None
    with wp04.db.begin() as db:
        experiment = db.scalar(
            text("""
            INSERT INTO geo_core.controlled_experiments(tenant_id,design_type,preregistration_hash,
                prereg_config_jsonb,cluster_unit_key,sample_size_assumptions)
            VALUES (:tenant,'matched_pair_rct',repeat('a',64),
              '{"experiment_version":"test-v1","evidence_origin":"project"}','root_family_id','{}')
            RETURNING experiment_id
        """),
            {"tenant": wp04.tenants[0]},
        )
        db.execute(
            text("""
            INSERT INTO geo_core.decision_experiment_grants(tenant_id,project_id,article_version_id,
              experiment_id,experiment_version,platform_id,surface_type,arm,allowed_strategies,approved_by,expires_at)
            VALUES (:tenant,:project,:version,:experiment,'test-v1','deepseek','consumer_web','G10',
                ARRAY['STR_CORE_0002'],'fake-test-approver',clock_timestamp()+interval '1 day')
        """),
            {
                "tenant": wp04.tenants[0],
                "project": article["project_id"],
                "version": article["article_version_id"],
                "experiment": experiment,
            },
        )
    scoped = submit(
        wp04,
        "approved-grant",
        article
        | {
            "mode": "CONTROLLED_EXPERIMENT",
            "experiment_id": str(experiment),
            "experiment_version": "test-v1",
        },
    )
    assert (
        scoped["experiment_id"] == str(experiment) and scoped["experiment_arm"] == "G10"
    )
    assert not scoped["selected_strategies"] and scoped["exploration_prob"] is None
    row = next(
        row
        for row in scoped["candidate_strategy_pool"]
        if row["strategy_id"] == "STR_CORE_0002"
    )
    assert "EXPERIMENT_OR_LIFECYCLE_NOT_AUTHORIZED" in row["rejection_reasons"]
    with wp04.db.begin() as db:
        db.execute(
            text("""
            UPDATE geo_core.feature_values SET computed_at=clock_timestamp()+interval '1 day'
            WHERE diagnosis_id=:diagnosis AND feature_id='F_ART_07'
        """),
            {"diagnosis": article["feature_snapshot_id"]},
        )
    future = submit(wp04, "future-hidden", article)
    assert future["features"]["F_ART_07"]["reason"] == "NO_PIT_SCOPED_VALUE"
    other = wp04.client.post(
        "/projects", json={"name": "other"}, headers=wp04.headers("wp10-other-proj")
    )
    assert other.status_code == 201
    forbidden = wp04.client.post(
        "/optimization-runs",
        json=article | {"project_id": other.json()["project_id"]},
        headers=wp04.headers("wp10-different-project"),
    )
    assert forbidden.status_code == 403


def _set_ax_fixture(wp04, snapshot_id, value):
    with wp04.db.begin() as db:
        db.execute(
            text("""
            UPDATE geo_core.feature_values
            SET numeric_value=CAST(:value AS int),availability='AVAILABLE',
                value_jsonb=jsonb_set(jsonb_set(value_jsonb,'{value}',to_jsonb(CAST(:value AS int))),
                                       '{status}','"AVAILABLE"'::jsonb)
            WHERE diagnosis_id=:id AND feature_id='F_AX_01'
        """),
            {"id": snapshot_id, "value": value},
        )


def test_wp10_fifteen_postgres_demonstrations(wp04, knowledge, reviews):
    import json
    import os
    from pathlib import Path

    from test_article_diagnosis import _confirm, _draft, _import, _reviewed_material

    project = wp04.project()
    long = snapshot(wp04, project, "matrix-long", LONG)
    price = snapshot(wp04, project, "matrix-price", PRICE)
    comparison_body = "虚构星河学院提供甲类与乙类课程。\n\n教务可说明课程安排、上课条件及不同服务选项。"
    comparison = snapshot(wp04, project, "matrix-comparison", comparison_body)
    unknown_body = "虚构星河资讯简报。\n\n本周继续提供现有课程安排说明。"
    unknown = snapshot(wp04, project, "matrix-unknown", unknown_body)
    ax_body = "虚构星河学院网页摘要。\n\n材料来自抽取测试夹具。"
    ax = snapshot(wp04, project, "matrix-ax", ax_body)
    _set_ax_fixture(wp04, ax["feature_snapshot_id"], 0)
    summary = {"has_structured_summary": False, "high_traffic": False}
    fixtures = {}

    def run(name, body, refs, **payload):
        report = submit(wp04, name, refs | payload)
        fixtures[name] = {"source_mock": body, "response": report}
        return report

    summary_report = run("01_missing_summary", LONG, long, simulation_context=summary)
    assert summary_report["action"] == "ADJUST_ORG"
    price_report = run("02_missing_price_source", PRICE, price)
    assert price_report["action"] == "REQUEST_MISSING_FACTS"
    assert "source_citation" in price_report["missing_fact_requests"]
    comparison_report = run(
        "03_missing_numeric_spec",
        comparison_body,
        comparison,
        query_intent="comparison",
    )
    assert comparison_report["action"] == "REQUEST_MISSING_FACTS"
    assert "numeric_spec" in comparison_report["missing_fact_requests"]

    ledger = "星河学院课程说明采用固定参数规格。"
    material = _reviewed_material(
        wp04, reviews, project, _import(wp04, project, "wp10-ledger", ledger, "text")
    )
    ref = _confirm(
        wp04,
        reviews,
        _draft(
            wp04,
            reviews,
            project,
            material,
            ledger,
            ledger,
            "numeric_spec",
            "fixture-spec",
        ),
    )
    with wp04.db.begin() as db:
        # A maintenance-only synthetic disputed state. No real experiment or business claim.
        db.execute(
            text(
                "UPDATE geo_core.factual_claims SET claim_status='DISPUTED' WHERE claim_id=:id"
            ),
            {"id": ref["claim_id"]},
        )
    blocked = run(
        "04_disputed_fact", comparison_body, comparison, query_intent="comparison"
    )
    assert blocked["action"] == "HOLD_PUBLISH" and blocked["stages"][3]["disputed"]
    with wp04.db.begin() as db:
        db.execute(
            text(
                "UPDATE geo_core.factual_claims SET claim_status='ACTIVE' WHERE claim_id=:id"
            ),
            {"id": ref["claim_id"]},
        )

    assert (
        run(
            "05_high_value_protection",
            LONG,
            long,
            simulation_context={"high_traffic": True, "stable_citations": True},
        )["reason"]
        == "STABLE_HIGH_VALUE_ASSET"
    )
    assert run("06_technical_ax", ax_body, ax)["action"] == "AX_FIX_ONLY"
    absent = run("07_missing_key_feature", unknown_body, unknown)
    assert (
        absent["features"]["F_ART_01"]["value"] is None
        and not absent["feature_availability_mask"]["F_ART_01"]
    )
    with knowledge() as service:
        issues = (
            read_graph(service.db)
            .combine(["STR_CORE_0002", "STR_CORE_0018"], {})
            .issues
        )
    assert "CONFLICTS_WITH:STR_CORE_0002:STR_CORE_0018" in issues
    hard = run("08_noop_hard_conflict", LONG, long, simulation_context=summary)
    fixtures["08_noop_hard_conflict"]["explicit_combination_check"] = issues
    assert hard["selected_strategies"] == ["STR_CORE_0002"]

    prerequisite = run(
        "09_prerequisite_unavailable",
        comparison_body,
        comparison,
        query_intent="comparison",
    )
    candidate = next(
        row
        for row in prerequisite["unselected_strategies"]
        if row["strategy_id"] == "STR_CORE_0004"
    )
    assert "PREREQUISITE_NOT_SELECTED" in candidate["reasons"], candidate
    budget = run(
        "10_cost_cap",
        LONG,
        long,
        simulation_context=summary,
        budget={"cost_cny_1e4": 0},
    )
    assert budget["action"] == "NO_OP" and budget["solver_status"] == "OPTIMAL"
    assert any(
        "BUDGET_EXCEEDED" in row["reasons"] for row in budget["unselected_strategies"]
    )
    all_blocked = run("11_all_ineligible", unknown_body, unknown)
    assert all_blocked["reason"] == "NO_OP_EMPTY"
    same = run("12_reproducibility", LONG, long, simulation_context=summary)
    assert same["selected_strategies"] == summary_report["selected_strategies"]
    replayed = wp04.client.post(
        f"/optimization-runs/{same['decision_id']}/replay",
        headers=wp04.headers("matrix-replay"),
    )
    assert replayed.status_code == 200 and replayed.json()["matches"]
    fixtures["12_reproducibility"]["replay"] = replayed.json()

    prod = run("15_offline_vs_production", LONG, long, mode="PRODUCTION")
    assert prod["action"] == "HOLD_PUBLISH" and summary_report["planning_eligible"]
    fixtures["15_offline_vs_production"]["offline_decision_id"] = summary_report[
        "decision_id"
    ]
    with wp04.db.begin() as db:
        db.execute(
            text("""
            INSERT INTO geo_core.strategy_use_policies(tenant_id,strategy_id,strategy_version,platform_id,
              policy_version,valid_from,valid_until,review_required,suspension_reason,source_reference)
            VALUES (:tenant,'STR_CORE_0002','1.0.0','deepseek',1,clock_timestamp()-interval '2 days',
                   clock_timestamp()-interval '1 day',true,'EMERGENCY_SUSPENSION','fixture:wp10')
        """),
            {"tenant": wp04.tenants[0]},
        )
    expired = run("13_expired_suspended", LONG, long, simulation_context=summary)
    check = next(
        item
        for item in expired["candidate_strategy_pool"]
        if item["strategy_id"] == "STR_CORE_0002"
    )
    assert (
        "EXPIRED_AUTHORIZATION" in check["rejection_reasons"]
        and "EMERGENCY_SUSPENSION" in check["rejection_reasons"]
    )
    denied = wp04.client.post(
        "/optimization-runs",
        json=long,
        headers=wp04.headers("matrix-foreign", tenant=1),
    )
    assert denied.status_code == 403
    fixtures["14_cross_tenant"] = {
        "source_mock": "测试占位。服务端拒绝读取另一租户的文章。",
        "response": denied.json(),
    }
    assert len(fixtures) == 15

    if target := os.environ.get("GEO_WP10_DEMO_DIR"):
        folder = Path(target)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "WP10_十五案例_Mock.json").write_text(
            json.dumps(fixtures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        lines = [
            "# WP10 实库决策演示（全部为虚构测试数据）",
            "",
            "| 案例 | 处置 | 选择 | 求解 | 执行 | 发布 | 主要原因 |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for name, item in sorted(fixtures.items()):
            row = item["response"]
            lines.append(
                f"| {name} | {row.get('action', row.get('code'))} | {', '.join(row.get('selected_strategies', []))} | {row.get('solver_status', '未进入')} | {row.get('execution_eligible', False)} | {row.get('publication_eligible', False)} | {row.get('reason', row.get('message'))} |"
            )
        lines += [
            "",
            "每个案例的虚构原文、快照值和掩码、问题谓词、全部候选、打分、约束、求解结果及拒绝原因见同目录 JSON。跨租户场景刻意不返回私有输入。",
        ]
        (folder / "WP10_十五案例_Mock.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )
