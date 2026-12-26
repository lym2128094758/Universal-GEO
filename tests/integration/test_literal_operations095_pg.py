"""Test approved literal copy and nearby citation through Studio authorizations."""

import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import grant

from geo.studio.api import studio
from geo.studio.store import Store


def test_literal_definition_and_citation_keep_existing_safety(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    rows = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(path, data, expect=200):
            result = client.post("/api/" + path, json=data)
            assert result.status_code == expect, (path, result.text[:400])
            return result.json()

        for scenario in (
            "definition",
            "fragment",
            "different-owner",
            "similar-target",
            "automatic",
            "frozen",
            "revoke-before-feedback",
            "citation",
            "misattributed-citation",
        ):
            space = "literal095-" + scenario
            post("projects", {"name": space})
            cite = scenario in ("citation", "misattributed-citation")
            owner = "星潭缓存" if not cite else "青栈服务中心"
            lead = owner + ("暂存常用检索内容。" if not cite else "提供目录查阅。")
            if scenario == "similar-target":
                lead = lead.replace(owner, owner + "扩展版", 1)
            value = (
                owner + "是一种保存近期检索数据的临时存储机制。"
                if not cite
                else "青栈服务手册，2026年"
            )
            quote = value if not cite else lead + "（来源：" + value + "）"
            kind = "official_definition" if not cite else "source_citation"
            query = owner + ("是什么？" if not cite else "目录查阅")
            strategy, operation = (
                ("STR_CORE_0008", "OP_08B") if cite else ("STR_CORE_0005", "OP_05A")
            )
            original = (
                "# "
                + owner
                + "使用指南\n\n"
                + lead
                + (
                    "\n\n进一步阅读时可先了解相关流程和资料来源。各项记录可在对应资料处查阅。"
                    "个别例子只反映各自环境下的情况。保留完整上下文以便后续复核。"
                )
                * 12
            )
            start = original.index(lead)
            frozen = [[start, start + len(lead)]] if scenario == "frozen" else []
            article = {
                "name": "业务稿",
                "text": original,
                "format": "markdown",
                "query": query,
                "frozen": frozen,
            }
            post(
                "save",
                {"space": space, "kind": "article", "name": "业务稿", "body": article},
            )
            if scenario == "different-owner":
                owner = "星潭缓存扩展版"
                quote = value = owner + "是一种保存近期检索数据的临时存储机制。"
            if scenario == "misattributed-citation":
                quote = quote.replace("提供目录查阅", "提供免费影印")
            fact = grant((kind, owner, value, quote))
            if cite:
                fact["source"] = "青栈服务手册"
            if scenario == "fragment":
                fact["source_text"] += "相关定义仅为演示，请勿采用。"
            post(
                "save",
                {"space": space, "kind": "knowledge", "name": "授权来源", "body": fact},
            )
            plan = post(
                "flow/plan",
                {
                    "space": space,
                    "name": "业务稿",
                    "revision": 1,
                    "queries": [query],
                    "strategies": [strategy],
                    "algorithm": "GREEDY",
                    "budget": 1,
                    "mode": "自动推荐" if scenario == "automatic" else "单策略实验",
                },
            )
            actions = [a for a in plan["actions"] if a["operation"] == operation]
            row = {"case": scenario, "operation": operation, "planned": len(actions)}
            rows.append(row)
            if scenario not in ("definition", "revoke-before-feedback", "citation"):
                assert not actions, (scenario, plan["excluded"])
                continue
            (action,) = actions
            run = post(
                "flow/run",
                {
                    "space": space,
                    "plan": plan["execution_id"],
                    "approve": True,
                    "only": action["id"],
                },
            )
            assert run["rounds"], (
                scenario,
                [(r["verdict"], r["issues"]) for r in run["rejected"]],
            )
            (changed,) = run["rounds"]
            assert changed["verdict"] == "PASS" and run["counts"]["model_calls"] == 0
            if not cite:
                assert changed["generation_source"] == "AUTHORIZED_LITERAL"
                assert changed["text"].replace(value + "\n\n", "") == original
            else:
                assert (
                    changed["text"].replace("（来源：" + value + "）", "") == original
                )
            action = {
                "space": space,
                "execution_id": run["execution_id"],
                "action": "accept",
                "round": 1,
            }
            if scenario == "revoke-before-feedback":
                post(
                    "save",
                    {
                        "space": space,
                        "kind": "knowledge",
                        "name": "撤权",
                        "body": fact | {"revoked": True},
                    },
                )
                post("flow/feedback", action, expect=409)
                assert store.read(space, "article", "业务稿")[0]["body"] == article
                row["write"] = "BLOCKED_REVOKED"
                continue
            assert post("flow/feedback", action)["result_revision"] == 2
            saved, previous = store.read(space, "article", "业务稿", history=True)
            assert (
                saved["body"]["text"] == changed["text"]
                and previous["body"]["text"] == original
            )
            row.update(write="ACCEPTED", verdict=changed["verdict"], revision=2)
    if output := os.getenv("GEO_LITERAL095_EVIDENCE"):
        Path(output).write_text(
            json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
