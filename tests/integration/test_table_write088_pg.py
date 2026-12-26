"""Exercise the parameter-table gate through real Studio plans, runs and approval."""

import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import grant

from geo.studio.api import studio
from geo.studio.store import Store
from scripts.probe_table087 import ORIGINAL, PARAGRAPH, QUOTES

OWNER = ("青栈甲型", "青栈乙型")
OLD_TABLE = "| 维护项 | 记录 |\n|---|---|\n| 巡查 | 已登记 |"
QUERY = "青栈甲型与青栈乙型额定功率对比"
NAME = "设备维护"


def test_parameter_projection_needs_authority_and_a_human_acceptance(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    observations = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(path, data, status=200):
            response = client.post("/api/" + path, json=data)
            assert response.status_code == status, (path, response.text[:360])
            return response.json()

        def save_fact(space, record, label=None):
            return post(
                "save",
                {
                    "space": space,
                    "name": label or record["id"],
                    "kind": "knowledge",
                    "body": record,
                },
            )

        for scenario in (
            "verified",
            "no-summary",
            "no-authorization",
            "mixed-source-version",
            "wrong-query",
            "unlike-units",
            "frozen-parameter",
            "automatic-mode",
            "stale-receipt",
        ):
            space = f"table088-{scenario}"
            post("projects", {"name": space})
            source = ORIGINAL.replace("维护指南", "维护与功率对比") + "\n\n" + OLD_TABLE
            quotes = QUOTES
            if scenario == "unlike-units":
                quotes = (QUOTES[0], QUOTES[1].replace("千瓦", "瓦"))
                source = source.replace(QUOTES[1], quotes[1])
            paragraph = "".join(quotes)
            frozen = [source.index(OLD_TABLE), len(source)]
            if scenario == "frozen-parameter":
                left = source.index(PARAGRAPH)
                frozen = [left, left + len(PARAGRAPH)]
            post(
                "save",
                {
                    "kind": "article",
                    "name": NAME,
                    "space": space,
                    "body": {
                        "name": NAME,
                        "text": source,
                        "query": QUERY,
                        "format": "markdown",
                        "frozen": [frozen],
                    },
                },
            )

            for owner, quote in zip(OWNER, quotes, strict=True):
                numeric = grant(
                    ("numeric_spec", owner, quote.removeprefix(owner), quote)
                )
                numeric.update(source="合成设备手册", version="rated-v1")
                if owner == OWNER[1]:
                    if scenario == "mixed-source-version":
                        numeric["version"] = "rated-v2"
                    if scenario == "no-authorization":
                        numeric["authorized"] = False
                save_fact(space, numeric)
            summary = "青栈设备参数对比：" + paragraph
            comparison = grant(("tier_AB_unique_fact", "青栈设备", summary, summary))
            comparison.update(source="合成设备手册", version="rated-v1", exclusive=True)
            if scenario != "no-summary":
                save_fact(space, comparison)

            params = {
                "space": space,
                "name": NAME,
                "revision": 1,
                "queries": [OWNER[0] if scenario == "wrong-query" else QUERY],
                "strategies": ["STR_CORE_0004"],
                "algorithm": "GREEDY",
                "budget": 2,
                "mode": "自动推荐" if scenario == "automatic-mode" else "单策略实验",
            }
            proposal = post("flow/plan", params)
            candidates = [a for a in proposal["actions"] if a["operation"] == "OP_04A"]
            info = {"scenario": scenario, "queued_for_review": len(candidates)}
            observations.append(info)
            if scenario not in ("verified", "stale-receipt", "unlike-units"):
                assert not candidates
                continue
            assert len(candidates) == 1, (
                scenario,
                proposal.get("excluded"),
                proposal.get("evidence"),
            )
            (action,) = candidates
            assert action["prerequisite"]["operation"] == "OP_13A"
            assert action["prerequisite"]["status"] == "BOUND"
            assert len(action["facts"]) == 3
            request = {
                "space": space,
                "plan": proposal["execution_id"],
                "approve": True,
                "only": action["id"],
            }
            if scenario == "stale-receipt":
                save_fact(space, comparison | {"revoked": True}, "撤回数据")
                post("flow/run", request, 409)
                info["receipt_revoked"] = True
                assert store.read(space, "article", NAME)[0]["revision"] == 1
                continue
            run = post("flow/run", request)
            if scenario == "unlike-units":
                (rejected,) = run["rejected"]
                assert rejected["verdict"] == "BLOCKED" and run["text"] == source
                assert "postcheck" not in rejected
                assert store.read(space, "article", NAME)[0]["revision"] == 1
                info["verdict"] = rejected["verdict"]
                continue
            (step,) = run["rounds"]
            assert step["operation"] == "OP_04A" and step["verdict"] == "PASS"
            assert run["best"] == 0 and run["text"] == source
            proof = step["postcheck"]
            assert (
                proof["operation"] == "WP13_PARAMETER_TABLE"
                and proof["status"] == "PASS"
            )
            assert tuple(source[a:b] for a, b in proof["source_spans"]) == QUOTES
            expected = step["text"]
            assert expected[: proof["start"]] + expected[proof["end"] :] == source
            assert expected.count(OLD_TABLE) == 1
            assert store.read(space, "article", NAME)[0]["revision"] == 1
            saved = post(
                "flow/feedback",
                {
                    "space": space,
                    "execution_id": run["execution_id"],
                    "action": "accept",
                    "round": 1,
                },
            )
            assert saved["result_revision"] == 2
            current, previous = store.read(space, "article", NAME, history=True)
            assert (
                current["body"]["text"] == expected
                and previous["body"]["text"] == source
            )
            assert not [
                a
                for a in post("flow/plan", params | {"revision": 2})["actions"]
                if a["operation"] == "OP_04A"
            ]
            info.update(
                verdict=step["verdict"],
                retained_revision=2,
                recommended_round=run["best"],
            )
    if destination := os.environ.get("GEO_TABLE088_EVIDENCE"):
        Path(destination).write_text(
            json.dumps(observations, ensure_ascii=False, indent=2), encoding="utf8"
        )
