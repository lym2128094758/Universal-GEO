"""Actual isolated HTTP calls for the versioned audience-layout operation."""

from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

from sqlalchemy import text
from test_article_diagnosis import _import
from test_wp11_plans import actor, build, review
from test_wp12_generation import enabled, post

_ = actor
SOURCE = "# 仓储服务手册\n\n为了确保交接一致，本手册说明预约、入库和复核的责任范围，所有关系都以已发生操作记录为准。\n\n"
AUDIENCE = "适合三类人群：已登记并完成培训的白班员工；须出示资格证明的外协人员；仅负责预约复核的值班员。"


def decide(
    wp04,
    project,
    headers,
    article,
    key,
    *,
    freezes=(),
    budget=None,
    intent="definition",
):
    scope = {
        "project_id": project["project_id"],
        "article_version_id": article["version_id"],
    }
    diagnosis = wp04.client.post(
        f"/articles/{article['source_article_id']}/diagnose",
        json=scope
        | {"diagnosis_config": {"parser_version": "wp08-ir-3", "freezes": freezes}},
        headers=wp04.headers(key + "-diagnose"),
    )
    assert diagnosis.status_code == 200, diagnosis.json()
    req = scope | {
        "feature_snapshot_id": diagnosis.json()["diagnosis_id"],
        "optimization_mode": "SOURCE_PRESERVING",
        "query_intent": intent,
    }
    if budget is not None:
        req["budget"] = budget
    response = wp04.client.post("/optimization-runs", json=req, headers=headers(key))
    assert response.status_code == 202, response.json()
    result = wp04.client.get(
        f"/optimization-runs/{response.json()['run_id']}", headers=wp04.headers()
    )
    assert result.status_code == 200, result.json()
    return result.json()


def test_r3_graph_budget_scope_and_candidate_lifecycle(wp04, actor):
    project = wp04.project()
    headers = actor(project)
    enabled(wp04, project)
    article = _import(wp04, project, "r3-synthetic", SOURCE + AUDIENCE)
    blocked = decide(wp04, project, headers, article, "r3-compare", intent="comparison")
    assert (
        blocked["solver_status"] == "OPTIMAL" and blocked["selected_strategies"] == []
    )
    assert ["STR_CORE_0004", "STR_CORE_0014"] in blocked["constraint_snapshot"][
        "requires"
    ]
    no_budget = decide(
        wp04,
        project,
        headers,
        article,
        "r3-no-budget",
        budget={"steps": 3, "edit_basis_points": 0},
    )
    assert not no_budget["selected_strategies"]
    report = decide(wp04, project, headers, article, "r3-case")
    assert report["selected_strategies"] == ["STR_CORE_0014"]
    plan = build(wp04, report).json()
    assert len(plan["slots"]) == 1 and plan["plan"]["authorized_fact_ids"] == []
    assert post(wp04, report, plan, headers("r3-early")).status_code == 409
    assert review(wp04, report, plan, headers("r3-review", 1)).status_code == 200
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(
            pool.map(
                lambda _: post(wp04, report, plan, headers("r3-concurrent")), range(2)
            )
        )
    assert all(r.status_code == 200 for r in responses), [r.json() for r in responses]
    receipt = responses[0].json()
    assert receipt == responses[1].json()
    v = receipt["candidate_version_id"]
    assert v and not receipt["is_mock"]
    verify = wp04.client.post(
        f"/article-versions/{v}/verify",
        json={"project_id": project["project_id"]},
        headers=headers("r3-verify", 1),
    )
    assert (
        verify.status_code == 200 and verify.json()["deterministic_status"] == "PASS"
    ), verify.json()
    assert not verify.json()["overall_pass"]
    with wp04.db.connect() as db:
        assert (
            db.scalar(text("SELECT count(*) FROM geo_core.wp12_generation_attempts"))
            == 1
        )
    bad = wp04.client.post(
        f"/article-versions/{v}/verify",
        json={"project_id": project["project_id"]},
        headers=wp04.headers("r3-other", tenant=1),
    )
    assert bad.status_code == 403
    wp04.client.app.state.wp12_isolated_projects = set()
    assert post(wp04, report, plan, headers("r3-concurrent")).status_code == 403


def test_r3_refuses_frozen_target_and_source_without_layout(wp04, actor):
    from hashlib import sha256

    from geo.document_processing.ir import parse_document

    project = wp04.project()
    headers = actor(project)
    enabled(wp04, project)
    raw = SOURCE + AUDIENCE
    article = _import(wp04, project, "r3-frozen-doc", raw)
    ir = parse_document(
        raw.encode(),
        "markdown",
        version_id=UUID(article["version_id"]),
        tenant_id=wp04.tenants[0],
        source_uri="fixture:freeze",
        parser_version="wp08-ir-3",
    )
    b = next(b for b in ir.blocks if b.original_text == AUDIENCE)
    freeze = (
        {
            "block_index": b.block_index,
            "original_sha256": sha256(AUDIENCE.encode()).hexdigest(),
            "reason": "Approved protected paragraph",
        },
    )
    result = decide(wp04, project, headers, article, "r3-frozen", freezes=freeze)
    assert not result["selected_strategies"]
    second = _import(wp04, project, "r3-no-layout-doc", SOURCE + "只限已经复核的订单。")
    no_layout = decide(wp04, project, headers, second, "r3-no-layout")
    assert no_layout["action"] == "NO_OP" and not no_layout["selected_strategies"]
