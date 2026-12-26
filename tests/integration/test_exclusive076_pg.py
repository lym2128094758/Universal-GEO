"""Versioned local source, actual read prerequisite and independent edit audit."""

import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import TAIL, grant
from test_scope_operations068_pg import EXTRA

from geo.build_strategy import fingerprint
from geo.studio.api import studio
from geo.studio.store import Store

OWNER = "云岚档案馆"
METRIC = OWNER + "本期新增馆藏"
FACT = METRIC + "120册。"
TARGET = OWNER + "的馆藏持续增加，可在阅览区查阅目录。"


def test_only_current_complete_exclusive_fact_can_be_inserted(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    records = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(path, data, status=200):
            response = client.post("/api/" + path, json=data)
            assert response.status_code == status, (path, response.text[:380])
            return response.json()

        for space in (
            "complete",
            "wrong-owner",
            "wrong-query",
            "ambiguous",
            "number-present",
            "fragment",
            "absent-flag",
            "false-flag",
            "unsigned",
            "expired",
            "revoked",
            "corrected",
            "cross-paragraph-conflict",
            "cross-paragraph-unit-mismatch",
            "same-owner-unrelated-quantity",
            "frozen",
            "revoked-after-plan",
            "revoked-after-run",
        ):
            post("projects", {"name": space})
            heading = "# 馆藏查阅手册\n\n"
            section = TARGET
            if space == "wrong-owner":
                section = "南坪书房和" + TARGET
            if space == "ambiguous":
                section += "\n\n" + OWNER + "设有阅览区。"
            if space == "number-present":
                section += "\n\n" + METRIC + "105册。"
            if space == "cross-paragraph-conflict":
                section += "\n\n馆藏简报写明" + OWNER + "新增馆藏本期为105册。"
            if space == "cross-paragraph-unit-mismatch":
                section += "\n\n馆藏简报写明" + OWNER + "新增馆藏本期为120份。"
            if space == "same-owner-unrelated-quantity":
                section += "\n\n馆藏简报写明" + OWNER + "有15位文献管理员。"
            raw = heading + section + TAIL + EXTRA
            query = METRIC + "多少？" if space != "wrong-query" else OWNER + "开放时间"
            source = {
                "name": "指南",
                "text": raw,
                "query": query,
                "format": "markdown",
                "frozen": (
                    [[len(heading), len(heading) + len(TARGET)]]
                    if space == "frozen"
                    else []
                ),
            }
            post(
                "save",
                {"space": space, "name": "指南", "kind": "article", "body": source},
            )
            evidence = grant(("tier_AB_unique_fact", OWNER, FACT, FACT))
            if space != "absent-flag":
                evidence["exclusive"] = space != "false-flag"
            if space == "fragment":
                evidence["source_text"] += "仅为展示示例，实际数据以正式统计为准。"
            if space == "unsigned":
                evidence["authorized"] = False
            if space == "expired":
                evidence["end"] = "2020-01-02"
            payload = {
                "space": space,
                "kind": "knowledge",
                "name": evidence["id"],
                "body": evidence,
            }
            if space == "complete":
                post("save", payload | {"body": evidence | {"exclusive": "true"}}, 422)
            post("save", payload)
            if space in ("revoked", "corrected"):
                post(
                    "save",
                    payload
                    | {
                        "name": "复核追加",
                        "body": evidence
                        | {"version": "second", "exclusive": False}
                        | ({"revoked": True} if space == "revoked" else {}),
                    },
                )
            params = {
                "space": space,
                "name": "指南",
                "revision": 1,
                "queries": [query],
                "strategies": ["STR_CORE_0013"],
                "algorithm": "AUTO",
                "budget": 1,
                "mode": "单策略实验",
            }
            plan = post("flow/plan", params)
            request = {"space": space, "plan": plan["execution_id"], "approve": True}
            if space == "complete":
                post("flow/run", request | {"approve": False}, 403)

            revocation = payload | {
                "name": "审批期间撤销",
                "body": evidence | {"version": "revoked", "revoked": True},
            }
            if space == "revoked-after-plan":
                assert plan["actions"]
                post("save", revocation)
                post("flow/run", request, 409)
                assert not store.read(space, "flow_run")
                records.append({"scenario": space, "approval_http": 409})
                continue
            run = post("flow/run", request)
            if space == "revoked-after-run":
                assert len(run["rounds"]) == 1
                post("save", revocation)
                post(
                    "flow/feedback",
                    {
                        "space": space,
                        "execution_id": run["execution_id"],
                        "action": "accept",
                        "round": 1,
                    },
                    409,
                )
                assert store.read(space, "article", "指南")[0]["revision"] == 1
                assert not store.read(space, "flow_feedback")
                records.append({"scenario": space, "accept_http": 409})
                continue
            records.append(
                {
                    "scenario": space,
                    "actions": [x["operation"] for x in plan["actions"]],
                    "exclusions": plan["excluded"],
                    "verdict": run["verdict"],
                    "rounds": len(run["rounds"]),
                    "rejected": len(run["rejected"]),
                    "issues": [x["issues"] for x in run["rejected"]],
                }
            )
            if space.startswith("cross-paragraph-"):
                assert len(plan["actions"]) == 1
                assert run["verdict"] == "NO_OP" and run["text"] == raw
                (declined,) = run["rejected"]
                assert not run["rounds"]
                assert declined["postcheck"]["status"] == "REVIEW_REQUIRED"
                assert declined["postcheck"]["operation"] == "OP_13D"
                assert declined["postcheck"]["candidate_sha256"] == fingerprint(
                    declined["text"]
                )
                assert any(f["code"] == "CASCADE_MISMATCH" for f in declined["issues"])
                assert store.read(space, "article", "指南")[0]["revision"] == 1
                records[-1]["postcheck"] = declined["postcheck"]
                continue
            if space not in ("complete", "same-owner-unrelated-quantity"):
                assert not plan["actions"] and run["verdict"] == "NO_OP", records[-1]
                assert run["text"] == raw
                continue

            assert [a["operation"] for a in plan["actions"]] == ["OP_13B"]
            assert len(run["rounds"]) == 1, records[-1]
            row = run["rounds"][0]
            assert row["verdict"] == "PASS" and row["operation"] == "OP_13B"
            assert row["postcheck"]["status"] == "DIAGNOSED"
            assert row["postcheck"]["operation"] == "OP_13D"
            assert row["postcheck"]["candidate_sha256"] == fingerprint(row["text"])
            assert (
                row["prerequisite"]
                == plan["actions"][0]["prerequisite"]
                == {
                    "operation": "OP_13A",
                    "status": "BOUND",
                    "source_sha256": fingerprint(raw),
                    "fact_ids": row["fact_ids"],
                }
            )
            assert row["text"] == raw.replace(TARGET, TARGET + "\n\n" + FACT)
            assert store.read(space, "article", "指南")[0]["body"]["text"] == raw
            assert (
                store.read(space, "flow_run", run["execution_id"])[0]["body"]["rounds"][
                    0
                ]["prerequisite"]
                == row["prerequisite"]
            )
            done = post(
                "flow/feedback",
                {
                    "space": space,
                    "execution_id": run["execution_id"],
                    "action": "accept",
                    "round": 1,
                },
            )
            assert done["result_revision"] == 2
            current, first = store.read(space, "article", "指南", history=True)
            assert (
                current["body"]["text"] == row["text"] and first["body"]["text"] == raw
            )
            records[-1].update(
                prerequisite=row["prerequisite"],
                execution_id=run["execution_id"],
                actual_patch=row["patches"],
                new_revision=done["result_revision"],
                independent_verdict=row["verdict"],
                postcheck=row["postcheck"],
            )
    if destination := os.getenv("GEO_OPS076_EVIDENCE"):
        Path(destination).write_text(
            json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
        )
