"""Only a complete, explicitly redacted anonymous case may enter the article."""

import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import TAIL, grant
from test_scope_operations068_pg import EXTRA

from geo.studio.api import studio
from geo.studio.store import Store

OWNER = "云岚档案馆"
CASE = OWNER + "匿名案例记录：一名参与者在工作人员引导下完成归档目录查阅。"
TARGET = OWNER + "设有馆藏查阅服务。"
QUERY = OWNER + "匿名案例有哪些？"


def test_redaction_must_be_explicit_complete_and_same_scope(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    observations = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(path, data, status=200):
            result = client.post("/api/" + path, json=data)
            assert result.status_code == status, (path, result.text[:340])
            return result.json()

        for space in (
            "case-complete",
            "case-not-redacted",
            "case-personal-label",
            "case-empty-authority",
            "case-source-fragment",
            "case-revoked",
            "case-already-there",
            "case-other-owner",
            "case-frozen",
        ):
            post("projects", {"name": space})
            heading = "# 馆藏案例\n\n"
            target = TARGET if space != "case-other-owner" else "前台对照" + TARGET
            text = heading + target + TAIL + EXTRA
            if space == "case-already-there":
                text += "\n\n" + CASE
            post(
                "save",
                {
                    "space": space,
                    "kind": "article",
                    "name": "馆藏案例",
                    "body": {
                        "name": "馆藏案例",
                        "text": text,
                        "query": QUERY,
                        "format": "markdown",
                        "frozen": [[len(heading), len(heading) + len(TARGET)]]
                        if space == "case-frozen"
                        else [],
                    },
                },
            )
            quote = (
                OWNER + "匿名案例记录：一名参与者的姓名已记入档案。"
                if space == "case-personal-label"
                else CASE
            )
            body = grant(("tier_AB_unique_fact", OWNER, quote, quote)) | {
                "exclusive": True,
                "redacted": space != "case-not-redacted",
                "authorized": space != "case-empty-authority",
            }
            if space == "case-source-fragment":
                body["source_text"] += "上述只是示例，尚未核实。"
            payload = {
                "space": space,
                "name": body["id"],
                "kind": "knowledge",
                "body": body,
            }
            post("save", payload)
            if space == "case-revoked":
                post(
                    "save",
                    payload
                    | {
                        "name": "撤回",
                        "body": body | {"revoked": True, "version": "revoked"},
                    },
                )
            plan = post(
                "flow/plan",
                {
                    "space": space,
                    "name": "馆藏案例",
                    "revision": 1,
                    "queries": [QUERY],
                    "strategies": ["STR_CORE_0013"],
                    "algorithm": "AUTO",
                    "budget": 1,
                    "mode": "单策略实验",
                },
            )
            run = post(
                "flow/run",
                {"space": space, "plan": plan["execution_id"], "approve": True},
            )
            observation = {
                "scenario": space,
                "execution_id": run["execution_id"],
                "operations": [a["operation"] for a in plan["actions"]],
                "verdict": run["verdict"],
                "excluded": plan["excluded"],
            }
            observations.append(observation)
            if space != "case-complete":
                assert not plan["actions"], observation
                assert run["verdict"] == "NO_OP" and run["text"] == text
                continue
            assert [a["operation"] for a in plan["actions"]] == ["OP_13C"]
            (round_one,) = run["rounds"]
            assert round_one["verdict"] == "PASS"
            assert round_one["prerequisite"]["operation"] == "OP_13A"
            assert round_one["text"] == text.replace(TARGET, TARGET + "\n\n" + CASE)
            result = post(
                "flow/feedback",
                {
                    "space": space,
                    "execution_id": run["execution_id"],
                    "action": "accept",
                    "round": 1,
                },
            )
            assert result["result_revision"] == 2
            current, previous = store.read(space, "article", "馆藏案例", history=True)
            assert current["body"]["text"] == round_one["text"]
            assert previous["body"]["text"] == text
            observation.update(retained_revision=2, patch=round_one["patches"])
    if target_file := os.getenv("GEO_REDACTED086_EVIDENCE"):
        Path(target_file).write_text(
            json.dumps(observations, indent=2, ensure_ascii=False), encoding="utf8"
        )
