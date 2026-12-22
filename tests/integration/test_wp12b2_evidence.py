"""Proof for B2 through the actual import, diagnose, review and execution entry points."""

import json
import os
from pathlib import Path

import pytest
from test_article_diagnosis import _confirm, _draft, _import, _reviewed_material
from test_wp10_decisions import snapshot, submit
from test_wp11_plans import actor, build, review
from test_wp12_generation import enabled, post

_ = actor


@pytest.mark.parametrize(
    ("kind", "quote", "operation"),
    [
        ("source_citation", "出处：星河学院课程服务说明。", "OP_08B"),
        ("temporal_metadata", "统计口径：截至2027年6月。", "OP_07B"),
    ],
)
def test_wp12b2_verbatim_evidence_pipeline(
    wp04, actor, reviews, kind, quote, operation
):
    project = wp04.project()
    headers = actor(project)
    enabled(wp04, project)
    material = _reviewed_material(
        wp04, reviews, project, _import(wp04, project, "evidence", quote, "text")
    )
    _confirm(
        wp04,
        reviews,
        _draft(wp04, reviews, project, material, quote, quote, kind, "mock-verified"),
    )
    original = (
        "星河学院提供12课时课程，报名流程按已登记课程目录执行。"
        if kind == "temporal_metadata"
        else "星河学院提供课程服务，报名流程和答疑安排需要从现行课程目录中核对。"
    )
    original += "\n\n" + (
        "教务流程以现有课程目录和对象的明确适用范围为基础。值班期间可核查报名记录。"
        * 12
    )
    flags = {"budget": {"steps": 1}}
    if kind == "source_citation":
        flags["simulation_context"] = {"has_price": True}
    decision = submit(wp04, "b2", snapshot(wp04, project, "b2", original) | flags)
    response = build(wp04, decision, "b2")
    assert response.status_code == 201, response.json()
    plan = response.json()
    assert [slot["operation_id"] for slot in plan["slots"]] == [operation], (
        decision["action"],
        decision["selected_strategies"],
        plan["unbound"],
    )
    assert review(wp04, decision, plan, headers("review")).status_code == 200
    response = post(wp04, decision, plan, headers("generate"))
    assert response.status_code == 200, response.json()
    result = response.json()
    assert result["status"] == "SUCCEEDED" and not result["is_mock"]
    assert (
        result["patches"][0]["cited_fact_ids"] == plan["slots"][0]["allowed_fact_ids"]
    )
    candidate = wp04.client.get(
        f"/article-versions/{result['candidate_version_id']}/diff",
        params={"project_id": project["project_id"]},
        headers=headers("diff"),
    )
    assert candidate.status_code == 200, candidate.json()
    before, after = original.split("\n\n", 1)
    assert candidate.json()["after"] == before + quote + "\n\n" + after
    if out := os.getenv("GEO_WP12B2_OUTPUT"):
        dest = Path(out)
        dest.mkdir(parents=True, exist_ok=True)
        data = {
            "fictional": True,
            "decision": decision,
            "plan": plan,
            **candidate.json(),
        }
        (dest / f"{operation}_正文对照_MockBusiness.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


def test_wp12b2_conclusion_slot_mock_through_gateway(wp04, actor):
    from sqlalchemy import text
    from test_wp10_decisions import LONG

    from geo.infrastructure.llm.adapter import Model
    from geo.infrastructure.llm.mock import MockLLMProviderAdapter

    project = wp04.project()
    headers = actor(project)
    enabled(wp04, project)
    refs = snapshot(wp04, project, "conclusion", LONG)
    decision = submit(
        wp04,
        "conclusion",
        refs
        | {
            "simulation_context": {
                "existing_conclusion": True,
                "protected_genre": False,
                "has_structured_summary": True,
            },
        },
    )
    plan = build(wp04, decision, "conclusion").json()
    assert [slot["operation_id"] for slot in plan["slots"]] == ["OP_01A"], decision[
        "selected_strategies"
    ]
    assert review(wp04, decision, plan, headers("review")).status_code == 200

    def factory(archive, slot, local):
        key, original = next(iter(local.items()))
        response = {
            "plan_id": archive["plan"]["plan_id"],
            "cited_fact_ids": [],
            "self_check_frozen_intact": True,
            "edits": [
                {
                    "block_id": key,
                    "action": "replace",
                    "new_text": "**要点：** " + original,
                }
            ],
        }
        return MockLLMProviderAdapter(
            Model(
                provider="mock",
                name="lead-transport",
                config_version="b2-fixture",
                is_mock=True,
            ),
            [json.dumps(response, ensure_ascii=False)],
        )

    wp04.client.app.state.wp12_mock_provider_factory = factory
    response = post(wp04, decision, plan, headers("execute"))
    assert response.status_code == 200, response.json()
    assert response.json()["is_mock"]
    assert response.json()["patches"][0]["operation_id"] == "OP_01A"
    with wp04.db.connect() as conn:
        assert (
            conn.scalar(
                text(
                    "SELECT count(*) FROM geo_core.cost_ledger WHERE is_mock AND charged_cny=0"
                )
            )
            == 1
        )
