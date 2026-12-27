from fastapi.testclient import TestClient

from geo.build_verify.semantic_edit import fresh_prose
from geo.studio.api import studio
from geo.studio.core_rewrite import execute, semantic_plan
from geo.studio.intelligence import diagnose
from geo.studio.opportunities import opportunities
from scripts.run_pipeline099 import offline_database

SOURCE = (
    "# 设置手册\n\n"
    "该系统仅适用于在室内使用的设备。该系统要求设备与本地网络连接，并且要求具备管理权限。"
    "\n\n### 网络设置\n\n开始设置前请确认网络连接。"
)


class LocalResponse:
    status_code = 200

    def json(self):
        return {
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "content": '{"replacement":"该系统的适用范围仅为在室内使用的设备。设备须连接本地网络，并且操作者须具备管理权限。"}'
                    },
                }
            ]
        }


class SimulatedTransport:
    def post(self, *args, **kwargs):
        return LocalResponse()


def test_each_block_keeps_separate_evidence_and_freeze_reasons():
    report = diagnose(SOURCE, ["设置需要哪些条件？", "设置费用是多少？"])
    assert len(report["frozen_features"]) == 20
    assert report["no_signal_means"] == "UNOBSERVED_OR_NO_PATTERN_MATCH"
    matches = opportunities(report, frozen=[(0, 12)])
    missing_cost = next(
        r for r in matches if r["problem_type"] == "QUERY_WITHOUT_LOCATED_COST"
    )
    headings = next(r for r in matches if r["problem_type"] == "HEADING_LEVEL_GAP")
    assert "HUMAN_SOURCE_REVIEW_REQUIRED" in missing_cost["blocking_reasons"]
    assert "HUMAN_SOURCE_REVIEW_REQUIRED" not in headings["blocking_reasons"]
    assert all(
        SOURCE[a:b] == r["original_evidence"]
        for r in matches
        for a, b in [r["editable_scope"]]
    )


def test_rewrite_never_retains_without_independent_clearance():
    queries = ["设置需要哪些条件？"]
    choices = opportunities(diagnose(SOURCE, queries))
    proposed = semantic_plan(SOURCE, "markdown", queries, choices, [])
    result = execute(
        SOURCE, "markdown", queries, [], proposed, local_model=SimulatedTransport()
    )
    assert result["candidate"] != SOURCE
    assert result["retained"] == SOURCE
    assert result["status"] in {"REVIEW_REQUIRED", "BLOCKED"}
    assert not result["adjudication"]["authorized_for_save"]


def test_semantic_guard_rejects_localized_unit_negation_and_scope_changes():
    before = "设备仅适用于室内，不得超过 8千瓦。"
    after = "设备适用于室内，可以超过 8万元。"
    result = fresh_prose(before, after, after, 0, len(before))
    assert result["status"] == "BLOCKED"
    assert {"QUANTITY_OR_UNIT_CHANGED", "QUALIFIER_OR_NEGATION_CHANGED"} <= set(
        result["guard_findings"]
    )


def test_getting_a_missing_fact_does_not_cancel_the_heading_route():
    with (
        offline_database() as db,
        TestClient(studio(db, workers=0), base_url="http://localhost") as client,
    ):
        space = "scoped-intelligence"
        assert client.post("/api/projects", json={"name": space}).status_code == 200
        assert (
            client.post(
                "/api/save",
                json={
                    "space": space,
                    "kind": "article",
                    "name": "draft",
                    "body": {
                        "name": "draft",
                        "text": SOURCE,
                        "format": "markdown",
                        "query": "设置费用是多少？",
                        "frozen": [],
                    },
                },
            ).status_code
            == 200
        )
        request = {
            "space": space,
            "name": "draft",
            "revision": 1,
            "queries": ["设置费用是多少？", "网络设置"],
        }
        offered = client.post("/api/flow/opportunities", json=request)
        assert offered.status_code == 200
        items = offered.json()["opportunities"]
        assert any(
            "HUMAN_SOURCE_REVIEW_REQUIRED" in r["blocking_reasons"] for r in items
        )
        assert any(
            r["problem_type"] == "HEADING_LEVEL_GAP" and r["directly_editable"]
            for r in items
        )
        a = client.post(
            "/api/flow/plan",
            json=request
            | {
                "optimization_track": "A",
                "mode": "自动推荐",
                "strategies": [],
                "budget": 1,
                "algorithm": "GREEDY",
            },
        )
        assert a.status_code == 200
        assert any(r["operation"] == "OP_11A" for r in a.json()["actions"])
        c = client.post(
            "/api/flow/plan",
            json=request
            | {
                "optimization_track": "C",
                "mode": "自动推荐",
                "strategies": [],
                "budget": 1,
                "algorithm": "GREEDY",
            },
        )
        assert c.status_code == 200
        assert c.json()["actions"] == []
