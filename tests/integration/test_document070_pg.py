"""Real-edit lookahead against fixed observations and the original checkpoint."""

import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_exclusive076_pg import FACT, METRIC, OWNER, TARGET
from test_recall17_pg import ALIAS, TAIL, grant
from test_scope_operations068_pg import EXTRA, RELATION

from geo.build_strategy import fingerprint
from geo.studio.api import studio
from geo.studio.store import Store


def test_document_lookahead_observes_real_successors(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    records = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(path, data):
            result = client.post("/api/" + path, json=data)
            assert result.status_code == 200, (path, result.text[:300])
            return result.json()

        scoped_article = "# 南坪\n\n南坪书房提供预约卡。" + TAIL + EXTRA
        owners = ("东桥馆", "北坡馆", "南泉馆", "西湾馆", "石阶馆")
        metrics = [name + "新增馆藏" for name in owners]
        facts = [metric + "120册。" for metric in metrics]
        short_notes = "\n\n".join(name + "提供纸质目录。" for name in owners)
        reports = [
            ("tier_AB_unique_fact", name, fact, fact)
            for name, fact in zip(owners, facts, strict=True)
        ]
        for space, text, queries, budget, sources, expected in (
            ("short", scoped_article, ["预约卡借阅凭证"], 1, [ALIAS, RELATION], []),
            (
                "enough",
                scoped_article,
                ["预约卡借阅凭证"],
                2,
                [ALIAS, RELATION],
                ["OP_09A", "OP_15E"],
            ),
            (
                "one-action",
                "# 馆藏查阅手册\n\n" + TARGET + TAIL + EXTRA,
                [METRIC + "多少？"],
                5,
                [("tier_AB_unique_fact", OWNER, FACT, FACT)],
                ["OP_13B"],
            ),
            *(
                (
                    f"multi-{budget}",
                    "# 馆藏简况\n\n" + short_notes + TAIL + EXTRA,
                    [metric + "多少？" for metric in metrics],
                    budget,
                    reports,
                    ["OP_13B"] * budget,
                )
                for budget in range(3, 6)
            ),
        ):
            post("projects", {"name": space})
            post(
                "save",
                {
                    "space": space,
                    "kind": "article",
                    "name": "手册",
                    "body": {
                        "name": "手册",
                        "format": "markdown",
                        "text": text,
                        "query": queries[0],
                        "frozen": [],
                    },
                },
            )
            for spec in sources:
                body = grant(spec)
                if spec[0] == "tier_AB_unique_fact":
                    body["exclusive"] = True
                post(
                    "save",
                    {
                        "space": space,
                        "kind": "knowledge",
                        "name": body["id"],
                        "body": body,
                    },
                )
            params = {
                "space": space,
                "name": "手册",
                "revision": 1,
                "queries": queries,
                "strategies": (
                    ["STR_CORE_0013"]
                    if space == "one-action" or space.startswith("multi-")
                    else ["STR_CORE_0009", "STR_CORE_0015"]
                ),
                "mode": "多轮动态优化",
                "algorithm": "DOCUMENT_H2",
                "budget": budget,
            }
            preview = post("flow/plan", params)
            report = preview["report"]
            assert report["scope_id"]
            assert report["horizon"] == min(budget, 2)
            assert report["status"] == "FEASIBLE" and report["optimal"] is False
            assert report["nodes"] <= report["probe_limit"]
            outcome = post(
                "flow/run",
                {"space": space, "plan": preview["execution_id"], "approve": True},
            )
            observed = [r["operation"] for r in outcome["rounds"]]
            assert observed == expected, (space, report, outcome["last_document_plan"])
            assert outcome["best"] == len(expected)
            assert [r["verdict"] for r in outcome["rounds"]] == ["PASS"] * len(expected)
            (saved,) = store.read(space, "flow_run")
            assert saved["body"]["last_document_plan"] == outcome["last_document_plan"]
            assert store.read(space, "article", "手册")[0]["body"]["text"] == text
            if space == "enough":
                first, second = outcome["rounds"]
                assert first["evaluation"]["score"] == 0
                assert RELATION[3] in second["text"]
                assert second["before"] == first["text"]
                path = [first["id"], second["id"]]
                child = next(
                    probe for probe in report["probes"] if probe["path"] == path
                )
                assert child["source"] == fingerprint(first["text"])
                assert child["candidate"] == fingerprint(second["text"])
                assert child["score"] == second["evaluation"]["score"] > 0
            if space.startswith("multi-"):
                scores = [r["evaluation"]["score"] for r in outcome["rounds"]]
                assert scores == sorted(set(scores)) and scores[0] > 0
                assert (
                    len(
                        {r["evaluation"]["candidate_sha256"] for r in outcome["rounds"]}
                    )
                    == budget
                )
                assert all(
                    a["text"] == b["before"]
                    for a, b in zip(outcome["rounds"], outcome["rounds"][1:])
                )
            if space == "short":
                assert report["probes"] and report["probes"][0]["score"] == 0
                assert outcome["text"] == text and outcome["verdict"] == "NO_OP"
            records.append(
                {
                    "scenario": space,
                    "plan": report,
                    "rounds": observed,
                    "checkpoint": outcome["best"],
                    "score": outcome["evaluation"]["score"],
                    "execution_id": outcome["execution_id"],
                }
            )
    if target := os.getenv("GEO_DOC070_EVIDENCE"):
        Path(target).write_text(
            json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
        )
