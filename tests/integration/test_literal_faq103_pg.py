"""Verify approved FAQ correction without replacing a real original claim."""

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import grant

from geo.studio.api import studio
from geo.studio.store import Store

OWNER = "青湾服务站"
QUESTION = OWNER + "在哪里登记？"
ANSWER = OWNER + "在一层窗口办理登记。"
PLACEHOLDER = "答：想立即体验吗？"


@pytest.mark.parametrize(
    "scenario",
    [
        "saved",
        "no-exclusive",
        "wrong-version",
        "different-scope",
        "frozen",
        "other-question",
        "unrelated-answer",
        "preserve-source-assertion",
        "automatic",
        "revoked",
        "fragment",
        "duplicate",
    ],
)
def test_faq_repair_requires_exact_current_approved_pair(db, scenario):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:
        space, name = "faq103", "窗口办理指南"

        def post(path, body, status=200):
            response = client.post("/api/" + path, json=body)
            assert response.status_code == status, (path, response.text[:300])
            return response.json()

        post("projects", {"name": space})
        original = (
            "# 青湾服务站的到场预约说明\n\n青湾服务站接受到场预约。"
            + "\n\n原件妥善留存在各项目的独立保管范围内。办理安排按现场说明确认。" * 10
            + "\n\n问："
            + QUESTION
            + "\n"
            + PLACEHOLDER
        )
        if scenario == "preserve-source-assertion":
            original = original.replace(PLACEHOLDER, "答：青湾服务站须在二层办理。")
        if scenario == "duplicate":
            original += "\n\n问：" + QUESTION + "\n" + PLACEHOLDER
        frozen = (
            [[original.rindex("问："), len(original)]] if scenario == "frozen" else []
        )
        article = {
            "space": space,
            "kind": "article",
            "name": name,
            "body": {
                "name": name,
                "text": original,
                "format": "markdown",
                "frozen": frozen,
            },
        }
        assert post("save", article) == 1
        answer = (
            OWNER + "提供全年阅览服务。" if scenario == "unrelated-answer" else ANSWER
        )
        quote = "问：" + QUESTION + "\n答：" + answer
        qa = grant(("verified_qa_fact", OWNER, answer, quote))
        exclusive = grant(("tier_AB_unique_fact", OWNER, answer, answer))
        qa.update(source="合成办事手册", version="guide-v1")
        exclusive.update(source="合成办事手册", version="guide-v1", exclusive=True)
        if scenario == "wrong-version":
            exclusive["version"] = "guide-v2"
        if scenario == "different-scope":
            exclusive["scope"] = "另一个用途"
        if scenario == "fragment":
            qa["source_text"] += "该场景只用于演示。"

        def knowledge(row):
            return {"space": space, "kind": "knowledge", "name": row["id"], "body": row}

        for row in (qa,) if scenario == "no-exclusive" else (qa, exclusive):
            assert post("save", knowledge(row)) == 1
        first = post(
            "flow/plan",
            {
                "space": space,
                "name": name,
                "revision": 1,
                "queries": [
                    OWNER + "何时开放？" if scenario == "other-question" else QUESTION
                ],
                "strategies": ["STR_CORE_0003"],
                "algorithm": "GREEDY",
                "budget": 1,
                "mode": "自动推荐" if scenario == "automatic" else "单策略实验",
            },
        )
        actions = [a for a in first["actions"] if a["operation"] == "OP_03C"]
        if scenario not in ("saved", "revoked", "unrelated-answer"):
            assert not actions, (scenario, first["excluded"])
        else:
            assert len(actions) == 1, (first["excluded"], first["evidence"])
            [action] = actions
            assert action["prerequisite"]["status"] == "BOUND"
            assert action["prerequisite"]["operation"] == "OP_13A"
            result = post(
                "flow/run",
                {
                    "space": space,
                    "plan": first["execution_id"],
                    "approve": True,
                    "only": action["id"],
                },
            )
            if scenario == "unrelated-answer":
                assert not result["rounds"] and result["best"] == 0
                [rejected] = result["rejected"]
                assert rejected["verdict"] == "REVIEW_REQUIRED"
                assert "QUERY_ANSWER_SCOPE_UNPROVEN" in {
                    i["code"] for i in rejected["issues"]
                }
                assert store.read(space, "article", name, True)[0]["revision"] == 1
                return
            assert result["rounds"], result["rejected"]
            [round_result] = result["rounds"]
            assert round_result["generation_source"] == "AUTHORIZED_LITERAL"
            assert round_result["verdict"] == "PASS"
            assert round_result["text"] == original.replace(
                PLACEHOLDER, "答：" + ANSWER
            )
            assert (
                result["counts"]["model_calls"] == 0 and result["publication"] is False
            )
            if scenario == "revoked":
                assert (
                    post("save", knowledge(qa | {"revoked": True}) | {"base": 1}) == 2
                )
            feedback = post(
                "flow/feedback",
                {
                    "space": space,
                    "execution_id": result["execution_id"],
                    "action": "accept",
                    "round": 1,
                },
                409 if scenario == "revoked" else 200,
            )
            if scenario == "saved":
                assert feedback["result_revision"] == 2
        history = store.read(space, "article", name, True)
        assert history[-1]["body"]["text"] == original
        assert len(history) == 1 + int(scenario == "saved")
