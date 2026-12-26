"""Verify a real negative intermediate checkpoint on a fixed evidence window."""

import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import ALIAS, grant
from test_scope_operations068_pg import RELATION

from geo.studio import flow
from geo.studio.api import studio
from geo.studio.store import Store

EARLY = "云岚档案索引保存纸本条目。云岚档案索引包含移交清单。云岚档案索引列出归档目录。"
FILLER = "进出阅览区域请保持走道通畅并遵循指引。"
LATE = "云岚档案索引可从咨询台领取。"
SOURCE = (
    "# 南坪\n\n南坪书房提供预约卡。\n\n\n\n"
    + EARLY
    + "\n\n"
    + (FILLER * 20)[:75]
    + "。\n\n"
    + LATE
    + "\n\n"
    + FILLER * 15
)
QUERIES = ["预约卡借阅凭证", "云岚档案索引"]


def test_verified_negative_prerequisite_real_edit(db, monkeypatch):
    command.upgrade(Config("alembic.ini"), "head")
    results = {}
    name = "预算边界对照"
    space = "研究草稿"
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(route, data):
            response = client.post("/api/" + route, json=data)
            assert response.status_code == 200, (route, response.text[:360])
            return response.json()

        post(
            "save",
            {
                "space": space,
                "name": name,
                "kind": "article",
                "body": {
                    "name": name,
                    "text": SOURCE,
                    "format": "markdown",
                    "query": QUERIES[0],
                    "frozen": [],
                },
            },
        )
        for evidence in map(grant, (ALIAS, RELATION)):
            post(
                "save",
                {
                    "space": space,
                    "name": evidence["id"],
                    "kind": "knowledge",
                    "body": evidence,
                },
            )
        params = {
            "space": space,
            "name": name,
            "revision": 1,
            "queries": QUERIES,
            "strategies": ["STR_CORE_0009", "STR_CORE_0015"],
            "algorithm": "DOCUMENT_H2",
            "budget": 2,
            "mode": "多轮动态优化",
        }
        for budget in (1, 2):
            plan = post("flow/plan", params | {"budget": budget, "runtime_ms": 5000})
            run = post(
                "flow/run",
                {"space": space, "plan": plan["execution_id"], "approve": True},
            )
            assert [op["operation"] for op in plan["actions"]] == ["OP_09A"]
            root_probe = next(
                p for p in plan["report"]["probes"] if len(p["path"]) == 1
            )
            assert (
                root_probe["verification"] == "PASS" and root_probe["score"] == -0.125
            )
            assert not run["rejected"]
            if budget == 1:
                assert (
                    run["text"] == SOURCE and run["best"] == 0 and run["rounds"] == []
                )
            else:
                assert [r["operation"] for r in run["rounds"]] == ["OP_09A", "OP_15E"]
                assert [r["evaluation"]["score"] for r in run["rounds"]] == [
                    -0.125,
                    0.125,
                ]
                assert run["text"] != SOURCE and run["best"] == 2
                assert run["rounds"][1]["before"] == run["rounds"][0]["text"]
            results[budget] = {
                "execution_id": run["execution_id"],
                "source_hash": run["evaluation"]["source_sha256"],
                "score": run["evaluation"]["score"],
                "checkpoint": run["best"],
                "path": [r["operation"] for r in run["rounds"]],
                "round_scores": [r["evaluation"]["score"] for r in run["rounds"]],
                "probes": plan["report"]["probes"],
            }
        # Force an overrun after the real atomic verifier completes its second edit.
        clock = [0.0]
        original_audit = flow.audit_candidate

        def delayed_audit(state, original, context, allowed, pick):
            verdict = original_audit(state, original, context, allowed, pick)
            if pick["operation"] == "OP_15E":
                clock[0] += 2.0
            return verdict

        with monkeypatch.context() as patch:
            patch.setattr(flow, "monotonic", lambda: clock[0])
            patch.setattr(flow, "audit_candidate", delayed_audit)
            timed_plan = post(
                "flow/plan", params | {"algorithm": "GREEDY", "runtime_ms": 1000}
            )
            timed_run = post(
                "flow/run",
                {"space": space, "plan": timed_plan["execution_id"], "approve": True},
            )
            assert timed_run["runtime"] == {
                "limit_ms": 1000,
                "elapsed_ms": 2000.0,
                "expired": True,
            }
            assert timed_run["best"] == 0 and timed_run["text"] == SOURCE
            assert [r["operation"] for r in timed_run["rounds"]] == ["OP_09A"]
            (timed_attempt,) = timed_run["rejected"]
            assert timed_attempt["operation"] == "OP_15E"
            assert any(
                f["code"] == "SHARED_TIME_BUDGET" for f in timed_attempt["issues"]
            )
            assert timed_run["evaluation"]["cost"]["attempted_edit_characters"] > 0

        with monkeypatch.context() as patch:
            ticks = iter(range(1000))
            patch.setattr(flow, "monotonic", lambda: next(ticks) / 100)
            for policy in ("GREEDY", "DOCUMENT_H2"):
                stopped = post(
                    "flow/plan", params | {"algorithm": policy, "runtime_ms": 1}
                )
                assert stopped["report"]["stop_reason"] == "SHARED_TIME_BUDGET"
                assert stopped["report"]["operations"] == []
        assert Store(db).read(space, "article", name)[0]["body"]["text"] == SOURCE
        results["forced_budget_overrun"] = {
            "runtime": timed_run["runtime"],
            "checkpoint": timed_run["best"],
            "safe_steps": len(timed_run["rounds"]),
            "rejected_operations": [r["operation"] for r in timed_run["rejected"]],
            "attempted_edit_characters": timed_run["evaluation"]["cost"][
                "attempted_edit_characters"
            ],
        }
    if destination := os.getenv("GEO_PLAN084_EVIDENCE"):
        Path(destination).write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8"
        )
