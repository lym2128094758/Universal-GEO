"""GEO-EXEC-001 signed local decisions, confirmed evidence, generation and WP13."""

import json
import os
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import text
from test_article_diagnosis import _confirm, _draft, _import, _reviewed_material
from test_wp11_plans import actor, build, review
from test_wp12_generation import enabled, post

_ = actor
ASSET = Path(__file__).resolve().parents[2] / "configs" / "benchmark"
ENTITY = "榆雷监测器"
QUOTE = "榆雷监测器连续记录时长为18小时，测试工况为室温20℃且关闭无线传输。"


def setup(wp04, actor, case, body, *, attested=True, entity=None):
    brand = None
    if entity:
        with wp04.db.begin() as db:
            brand = db.scalar(
                text(
                    "INSERT INTO geo_core.brands(tenant_id,brand_name) VALUES (:tenant,:name) RETURNING brand_id"
                ),
                {"tenant": wp04.tenants[0], "name": entity},
            )
    p = wp04.client.post(
        "/projects",
        headers=wp04.headers(f"project-{case}"),
        json={
            "name": f"隔离合成-{case}",
            "project_config": {"isolated_unpublished": attested},
            "brand_id": str(brand) if brand else None,
        },
    )
    assert p.status_code == 201, p.json()
    project = p.json()
    headers = actor(project)
    enabled(wp04, project)
    wp04.client.app.state.wp12_exec001_projects = {
        (wp04.tenants[0], UUID(project["project_id"]))
    }
    article = _import(wp04, project, f"article-{case}", body)
    return project, headers, article


def decision(wp04, case, project, headers, article):
    scope = {
        "project_id": project["project_id"],
        "article_version_id": article["version_id"],
    }
    diagnosis = wp04.client.post(
        f"/articles/{article['source_article_id']}/diagnose",
        headers=headers(f"diagnose-{case}"),
        json=scope | {"diagnosis_config": {"parser_version": "wp08-ir-3"}},
    )
    assert diagnosis.status_code == 200, diagnosis.json()
    accepted = wp04.client.post(
        "/optimization-runs",
        headers=headers(f"decision-{case}"),
        json=scope
        | {
            "feature_snapshot_id": diagnosis.json()["diagnosis_id"],
            "optimization_mode": "KNOWLEDGE_ENHANCED",
        },
    )
    assert accepted.status_code == 202, accepted.json()
    detail = wp04.client.get(
        f"/optimization-runs/{accepted.json()['run_id']}", headers=wp04.headers()
    )
    assert detail.status_code == 200, detail.json()
    return detail.json(), diagnosis.json()


def execute(wp04, case, report, headers):
    planned = build(wp04, report, f"plan-{case}")
    assert planned.status_code == 201, planned.json()
    plan = planned.json()
    no_review = post(wp04, report, plan, headers(f"unapproved-{case}"))
    assert no_review.status_code == 409, no_review.json()
    approved = review(wp04, report, plan, headers(f"approve-{case}", 1))
    assert approved.status_code == 200, approved.json()
    reply = post(wp04, report, plan, headers(f"run-{case}"))
    assert reply.status_code == 200, reply.json()
    receipt = reply.json()
    assert receipt["status"] == "SUCCEEDED", receipt
    assert post(wp04, report, plan, headers(f"run-{case}")).json() == receipt
    candidate = receipt["candidate_version_id"]
    diff = wp04.client.get(
        f"/article-versions/{candidate}/diff",
        params={"project_id": report["project_id"]},
        headers=headers(f"diff-{case}"),
    )
    assert diff.status_code == 200, diff.json()
    checked = wp04.client.post(
        f"/article-versions/{candidate}/verify",
        json={"project_id": report["project_id"]},
        headers=headers(f"verify-{case}", 1),
    )
    assert checked.status_code == 200, checked.json()
    return {
        "plan": plan,
        "approval": approved.json(),
        "receipt": receipt,
        "diff": diff.json(),
        "wp13": checked.json(),
    }


def save(case, data):
    if path := os.getenv("GEO_EXEC001_SYNTHETIC_OUTPUT"):
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        (path / f"{case}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )


@pytest.mark.parametrize(
    ("case", "asset", "operations"),
    [
        ("summary", "geo_exec001_education.md", ["OP_02B"]),
        ("condition", "geo_exec001_industrial.md", ["OP_06B"]),
        ("missing", "geo_exec001_industrial.md", []),
    ],
)
def test_exec001_signed_pipeline(wp04, actor, reviews, case, asset, operations):
    body = (ASSET / asset).read_text(encoding="utf-8-sig").strip()
    project, headers, article = setup(
        wp04, actor, case, body, entity=ENTITY if case != "summary" else None
    )
    material = None
    if case == "condition":
        material = _reviewed_material(wp04, reviews, project, article)
        _confirm(
            wp04,
            reviews,
            _draft(
                wp04,
                reviews,
                project,
                material,
                body,
                QUOTE,
                "condition_spec",
                18,
                subject=ENTITY,
                unit="小时",
            ),
        )
    report, diagnosis = decision(wp04, case, project, headers, article)
    data = {
        "synthetic": True,
        "source": body,
        "decision": report,
        "diagnosis": diagnosis,
    }
    if not operations:
        save(case, data)
        assert report["action"] == "REQUEST_MISSING_FACTS", report["rejection_reasons"]
        return
    save(case, data)
    data.update(execute(wp04, case, report, headers))
    save(case, data)
    assert [p["operation_id"] for p in data["receipt"]["patches"]] == operations
    assert (
        not data["receipt"]["is_mock"]
        and data["receipt"]["result"]["api_cost_cny"] == 0
    )
    assert data["wp13"]["deterministic_status"] == "PASS", data["wp13"]
    assert data["wp13"]["validators"]["nli"]["status"] == "NOT_RUN"
    assert not data["wp13"]["publication_eligible"]
    patch = data["receipt"]["patches"][0]
    left = patch["original_byte_start"]
    after = data["diff"]["after"].encode()
    assert (
        after[:left]
        + patch["before"].encode()
        + after[left + len(patch["after"].encode()) :]
        == body.encode()
    )
    assert data["diff"]["before"] == body
    assert data["diff"]["after"] != body
