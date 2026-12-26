"""Run a closed extractive summary through the workbench and independent WP13."""

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.studio.api import studio
from geo.studio.store import Store

FIRST = "青湾服务站在标准时段下登记窗口为2个。"
SECOND = "青湾服务站在预约时段下服务时长为30分钟。"
ORIGINAL = (
    "# 青湾服务站办理指南\n\n"
    "到场人员先阅读办理说明，接着按预约记录进入指定区域。\n\n"
    "## 到场安排\n\n" + FIRST + "\n\n"
    "## 预约安排\n\n"
    + SECOND
    + "\n\n"
    + "现场动态按工作记录核对。前往大厅前可以查看公开指引，并且随身保管所需材料。\n\n"
    * 10
)


@pytest.mark.parametrize(
    "scenario",
    [
        "retained",
        "frozen",
        "duplicate",
        "alternate-values",
        "exception",
        "unrelated-query",
    ],
)
def test_summary_preserves_exact_unique_conditioned_paragraphs(db, scenario):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:
        name = space = "closed-summary103"

        def post(path, body):
            response = client.post("/api/" + path, json=body)
            assert response.status_code == 200, (path, response.text[:300])
            return response.json()

        post("projects", {"name": space})
        original = ORIGINAL + {
            "duplicate": FIRST,
            "alternate-values": "登记窗口以后为3个。",
            "exception": "上述安排遇夜间紧急情况除外。",
        }.get(scenario, "")
        start = original.index(FIRST)
        frozen = [[start, start + len(FIRST)]] if scenario == "frozen" else []
        assert (
            post(
                "save",
                {
                    "space": space,
                    "kind": "article",
                    "name": name,
                    "body": {
                        "name": name,
                        "text": original,
                        "format": "markdown",
                        "frozen": frozen,
                    },
                },
            )
            == 1
        )
        proposal = post(
            "flow/plan",
            {
                "space": space,
                "name": name,
                "revision": 1,
                "queries": [
                    "押金如何退款？"
                    if scenario == "unrelated-query"
                    else "青湾服务站登记窗口和服务时长"
                ],
                "strategies": ["STR_CORE_0002"],
                "algorithm": "GREEDY",
                "budget": 1,
                "mode": "单策略实验",
            },
        )
        actions = [a for a in proposal["actions"] if a["operation"] == "OP_02B"]
        if scenario != "retained":
            assert not actions, (scenario, proposal["excluded"])
            return
        assert len(actions) == 1, proposal["excluded"]
        [action] = actions
        assert action["prerequisite"]["operation"] == "OP_02A"
        result = post(
            "flow/run",
            {
                "space": space,
                "plan": proposal["execution_id"],
                "approve": True,
                "only": action["id"],
            },
        )
        assert result["rounds"], result["rejected"]
        [row] = result["rounds"]
        assert (
            row["verdict"] == "PASS" and row["generation_source"] == "EXTRACTIVE_SOURCE"
        )
        receipt = row["postcheck"]
        assert receipt["operation"] == "WP13_EXTRACTIVE_SUMMARY"
        assert [original[a:b] for a, b in receipt["source_spans"]] == [FIRST, SECOND]
        candidate = row["text"]
        a, b = receipt["start"], receipt["end"]
        assert candidate[:a] + candidate[b:] == original
        assert verify(original, candidate)["status"] == "BLOCKED"
        [edit] = row["patches"]
        for old, new in (("2个", "2元"), ("2个", "20个"), ("在标准时段下", "")):
            changed = candidate[:a] + candidate[a:b].replace(old, new) + candidate[b:]
            patch = edit | {"after": edit["after"].replace(old, new, 1)}
            bad = verify(
                original,
                changed,
                patches=[patch],
                source_sha256=fingerprint(original),
                allow_extractive_summary=True,
            )
            assert bad["status"] != "PASS" and "extractive_summary" not in bad
        assert (
            post(
                "flow/feedback",
                {
                    "space": space,
                    "execution_id": result["execution_id"],
                    "action": "accept",
                    "round": 1,
                },
            )["result_revision"]
            == 2
        )
        saved, old = store.read(space, "article", name, True)
        assert saved["body"]["text"] == candidate and old["body"]["text"] == original
