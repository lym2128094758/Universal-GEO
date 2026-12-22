"""Exercise the actual WP10/11/12 PostgreSQL and object-store chain."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy import text
from test_wp10_decisions import LONG, snapshot, submit
from test_wp11_plans import SUMMARY, actor, build, review

from geo.infrastructure.llm.adapter import Model
from geo.infrastructure.llm.mock import MockLLMProviderAdapter

_ = actor


def setup(wp04, actor, *, no_op=False):
    project = wp04.project()
    headers = actor(project)
    report = submit(
        wp04,
        "wp12",
        snapshot(wp04, project, "wp12", LONG)
        | {
            "simulation_context": {"high_traffic": True, "stable_citations": True}
            if no_op
            else SUMMARY
        },
    )
    plan = build(wp04, report).json()
    return project, headers, report, plan


def post(wp04, report, plan, headers):
    return wp04.client.post(
        f"/optimization-runs/{report['decision_id']}/generate",
        json={
            "project_id": report["project_id"],
            "plan_id": plan["plan"]["plan_id"],
            "expected_plan_hash": plan["plan_hash"],
        },
        headers=headers,
    )


def enabled(wp04, project):
    from uuid import UUID

    wp04.client.app.state.wp12_isolated_projects = {
        (wp04.tenants[0], UUID(project["project_id"]))
    }


def test_generate_approval_scope_versions_diff_and_idempotency(wp04, actor):
    project, headers, report, plan = setup(wp04, actor)
    assert post(wp04, report, plan, headers("default")).status_code == 403
    enabled(wp04, project)
    assert (
        post(wp04, report, plan, headers("unapproved")).json()["code"]
        == "ERR_GENERATION_APPROVAL_REQUIRED"
    )
    approval = review(wp04, report, plan, headers("approve"))
    assert approval.status_code == 200, approval.json()
    response = post(wp04, report, plan, headers("generate"))
    assert response.status_code == 200, response.json()
    data = response.json()
    assert data["status"] == "SUCCEEDED" and data["is_mock"]
    assert data["result"]["api_cost_cny"] == 0 and not data["execution_eligible"]
    assert (
        data["verification_status"] == "PENDING_WP13"
        and not data["publication_eligible"]
    )
    candidate = data["candidate_version_id"]
    assert (
        candidate
        and post(wp04, report, plan, headers("generate")).json()["candidate_version_id"]
        == candidate
    )
    assert (
        post(wp04, report, plan, headers("second-key")).json()["candidate_version_id"]
        == candidate
    )
    url = f"/article-versions/{candidate}/diff"
    diff = wp04.client.get(
        url, params={"project_id": project["project_id"]}, headers=headers("diff")
    )
    assert diff.status_code == 200, diff.json()
    detail = diff.json()
    assert detail["before"] == LONG and detail["after"] == "**要点：** " + LONG
    assert detail["patches"][0]["original_byte_start"] == 0
    assert detail["receipt"]["freeze"]["verified"]
    assert (
        wp04.client.get(
            url,
            params={"project_id": project["project_id"]},
            headers=wp04.headers(tenant=1),
        ).status_code
        == 403
    )
    article = wp04.client.get(
        f"/articles/{report['source_article_id']}", headers=wp04.headers()
    )
    assert article.json()["version_id"] == report["article_version_id"]
    assert (
        wp04.client.get(
            f"/article-versions/{candidate}", headers=wp04.headers()
        ).status_code
        == 403
    )
    with wp04.db.connect() as db:
        assert (
            db.scalar(text("SELECT count(*) FROM geo_core.wp12_generation_attempts"))
            == 1
        )
        assert db.scalar(text("SELECT count(*) FROM geo_core.factual_claims")) == 0
    if path := os.getenv("GEO_WP12A_OUTPUT"):
        output = Path(path)
        output.mkdir(parents=True, exist_ok=True)
        (output / "WP12A_隔离生成_Mock.json").write_text(
            json.dumps(
                {"decision": report, "plan": plan, **detail},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )


def test_mock_failure_is_audited_and_no_candidate_written(wp04, actor):
    project, headers, report, plan = setup(wp04, actor)
    enabled(wp04, project)
    assert review(wp04, report, plan, headers("approve")).status_code == 200

    def factory(*args):
        return MockLLMProviderAdapter(
            Model(
                provider="mock",
                name="malformed-fixture",
                config_version="test",
                is_mock=True,
            ),
            ["{", "[]", '{"publication_eligible": true}'],
        )

    wp04.client.app.state.wp12_mock_provider_factory = factory
    first = post(wp04, report, plan, headers("bad"))
    second = post(wp04, report, plan, headers("bad"))
    assert first.status_code == second.status_code == 409
    assert first.json() == second.json()
    assert first.json()["code"] == "ERR_GENERATION_RESPONSE_INVALID"
    with wp04.db.connect() as db:
        assert (
            db.scalar(
                text(
                    "SELECT count(*) FROM geo_core.wp12_generation_attempts WHERE status='FAILED'"
                )
            )
            == 1
        )
        assert (
            db.scalar(
                text(
                    "SELECT count(*) FROM geo_core.article_versions WHERE origin_type='system_generated'"
                )
            )
            == 0
        )


def test_no_op_approved_uses_no_model_and_stores_no_candidate(wp04, actor):
    project, headers, report, plan = setup(wp04, actor, no_op=True)
    enabled(wp04, project)
    assert review(wp04, report, plan, headers("approve")).status_code == 200
    assert plan["disposition"] == "PRESERVE_ORIGINAL"
    wp04.client.app.state.wp12_mock_provider_factory = lambda *_: pytest.fail(
        "NO_OP invoked a model"
    )
    response = post(wp04, report, plan, headers("identity"))
    assert response.status_code == 200, response.json()
    result = response.json()
    assert result["status"] == "NO_OP" and result["candidate_version_id"] is None
    assert (
        result["generated_sha256"] == result["source_sha256"] and not result["is_mock"]
    )


def test_concurrent_execution_and_human_branch_remains_current(wp04, actor):
    project, headers, report, plan = setup(wp04, actor)
    enabled(wp04, project)
    assert review(wp04, report, plan, headers("approve")).status_code == 200
    with ThreadPoolExecutor(2) as pool:
        calls = [
            pool.submit(post, wp04, report, plan, headers(f"parallel-{i}"))
            for i in range(2)
        ]
        replies = [call.result() for call in calls]
    assert all(r.status_code == 200 for r in replies)
    assert len({r.json()["candidate_version_id"] for r in replies}) == 1
    original = report["article_version_id"]
    new = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(
            project,
            article_id=report["source_article_id"],
            parent_version_id=original,
            content=LONG + "\n\n人工修订。",
        ),
        headers=wp04.headers("human-revision"),
    )
    assert new.status_code == 201, new.json()
    assert new.json()["article"]["parent_version_id"] == original
    assert new.json()["article"]["version_num"] == 2
    response = post(wp04, report, plan, headers("after-human"))
    assert (
        response.status_code == 409
        and response.json()["code"] == "ERR_PLAN_VERSION_STALE"
    )


def test_candidate_write_failure_does_not_advance_versions(wp04, actor, monkeypatch):
    from geo.infrastructure.storage.local_store import LocalStore
    from geo.infrastructure.storage.object_store import StorageError

    project, headers, report, plan = setup(wp04, actor)
    enabled(wp04, project)
    assert review(wp04, report, plan, headers("approve")).status_code == 200

    def fail_write(*args):
        raise StorageError("fictional candidate object failure")

    monkeypatch.setattr(LocalStore, "put_bytes", fail_write)
    failed = post(wp04, report, plan, headers("storage-failure"))
    assert (
        failed.status_code == 409
        and failed.json()["code"] == "ERR_GENERATION_PERSISTENCE"
    )
    with wp04.db.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM geo_core.article_versions")) == 1
        assert (
            db.scalar(
                text(
                    "SELECT count(*) FROM geo_core.wp12_generation_attempts WHERE status='FAILED'"
                )
            )
            == 1
        )


def test_preflight_is_read_only_and_respects_isolated_project(wp04, actor):
    project, headers, report, plan = setup(wp04, actor)
    op = plan["slots"][0]
    path = f"/optimization-runs/{report['decision_id']}/edit-preflight"
    params = {
        "project_id": project["project_id"],
        "operation_id": op["operation_id"],
        "block_id": op["target_block_ids"][0],
        "mode": "SOURCE_PRESERVING",
    }
    assert (
        wp04.client.get(path, params=params, headers=headers("preflight")).status_code
        == 403
    )
    enabled(wp04, project)
    preview = wp04.client.get(path, params=params, headers=headers("preflight"))
    assert preview.status_code == 200, preview.json()
    data = preview.json()
    assert (
        data["candidate_recalled"]
        and data["strategy_eligible"]
        and data["target_located"]
    )
    assert not data["operation_executable"] and not data["executed"]
    assert data["verification"] == "NOT_RUN"
    assert (
        wp04.client.get(path, params=params, headers=wp04.headers(tenant=1)).status_code
        == 403
    )
    blocked = wp04.client.get(
        path.replace("edit-preflight", "shadow-heading"),
        params={"project_id": project["project_id"]},
        headers=headers("preflight"),
    )
    assert blocked.status_code == 409, blocked.json()
    assert blocked.json()["code"] == "ERR_PREVIEW_NOT_ELIGIBLE"


def test_shadow_heading_edits_isolated_markdown(wp04, actor):
    from uuid import UUID

    from test_article_diagnosis import _import

    project = wp04.project()
    headers = actor(project)
    enabled(wp04, project)
    with wp04.db.begin() as db:
        brand = db.scalar(
            text("""
            INSERT INTO geo_core.brands(tenant_id,brand_name)
            VALUES (:tenant,'虚构独立观测站') RETURNING brand_id
        """),
            {"tenant": wp04.tenants[0]},
        )
        db.execute(
            text(
                "UPDATE geo_core.content_portfolios SET brand_id=:brand WHERE portfolio_id=:project"
            ),
            {"brand": brand, "project": UUID(project["project_id"])},
        )
    body = (
        "# 山地观测记录\n\n本页记录观测条件。\n\n#### 阴坡测量\n\n"
        "观测点温度为12℃，雨天停测。记录中的判断只适用于本次现场。"
    )
    article = _import(wp04, project, "shadow-heading", body, "markdown")
    scope = {
        "project_id": project["project_id"],
        "article_version_id": article["version_id"],
    }
    diagnosis = wp04.client.post(
        f"/articles/{article['source_article_id']}/diagnose",
        json=scope,
        headers=wp04.headers("shadow-heading-diagnose"),
    )
    assert diagnosis.status_code == 200, diagnosis.json()
    report = submit(
        wp04,
        "shadow-heading-run",
        scope | {"feature_snapshot_id": diagnosis.json()["diagnosis_id"]},
    )
    assert "STR_CORE_0011" in report["selected_strategies"], [
        (item["strategy_id"], item["rejection_reasons"])
        for item in report["candidate_strategy_pool"]
    ]
    url = f"/optimization-runs/{report['decision_id']}/shadow-heading"
    params = {"project_id": project["project_id"]}
    response = wp04.client.get(
        url, params=params, headers=headers("shadow-heading-read")
    )
    assert response.status_code == 200, response.json()
    output = response.json()
    assert output["candidate"] == body.replace("#### 阴坡测量", "## 阴坡测量")
    assert not output["publication_eligible"]
    preflight = wp04.client.get(
        url.replace("shadow-heading", "edit-preflight"),
        params=params | {"operation_id": "OP_11A", "mode": "SOURCE_PRESERVING"},
        headers=headers("heading-preflight"),
    )
    assert preflight.status_code == 200, preflight.json()
    assessment = preflight.json()
    assert assessment["operation_executable"] and not assessment["executed"]
    assert assessment["target_block_id"] == output["patch"]["block_id"]
    assert (
        wp04.client.get(url, params=params, headers=headers("shadow-replay")).json()
        == output
    )

    wp04.client.app.state.wp12_isolated_projects = set()
    denied = wp04.client.get(url, params=params, headers=headers("revoked-isolation"))
    assert denied.status_code == 403
