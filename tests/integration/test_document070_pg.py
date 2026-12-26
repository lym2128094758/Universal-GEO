"""Real-edit lookahead against fixed observations and the original checkpoint."""

import json
import os
from base64 import b64encode
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_exclusive076_pg import FACT, METRIC, OWNER, TARGET
from test_recall17_pg import ALIAS, TAIL, grant
from test_scope_operations068_pg import EXTRA, RELATION

from geo.build_strategy import fingerprint
from geo.studio import api
from geo.studio.api import studio
from geo.studio.lab2 import dispatch2
from geo.studio.store import Store


def test_document_lookahead_observes_real_successors(db, tmp_path, monkeypatch):
    monkeypatch.setattr(api, "ROOT", tmp_path)
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    records = []
    learning = None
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
            origin = {}
            if space == "one-action":
                imported = post(
                    "import",
                    {
                        "space": space,
                        "format": "markdown",
                        "data": b64encode(text.encode()).decode("ascii"),
                    },
                )
                assert imported["text"] == text
                assert imported["origin"]["sha256"] == fingerprint(text)
                origin["origin"] = imported["origin"]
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
                        **origin,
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
            trace = saved["body"]["decision_trace"]
            assert trace["mechanism"] == "deterministic_rule"
            assert trace["propensity"] is None and trace["causal_gain"] is None
            assert trace["recommended_checkpoint"] == outcome["best"]
            attempts = [d for d in trace["decisions"] if d["selected"]]
            assert [d["selected"] for d in attempts] == [
                r["id"] for r in outcome["rounds"]
            ]
            if space == "one-action":
                assert len(attempts) == 1
                decision = attempts[0]
                round_one = outcome["rounds"][0]
                assert decision["input_sha256"] == fingerprint(round_one["before"])
                assert (
                    decision["observation"]["local_step_score"]
                    == round_one["evaluation"]["step_score"]
                )
                assert decision["observation"]["edit_characters"] > 0
                assert decision["authorized_snapshot"] == outcome["stamp"]
                assert any(c["id"] == round_one["id"] for c in decision["candidates"])
                store.save(
                    space,
                    "article",
                    "固定对照",
                    {
                        "name": "固定对照",
                        "format": "markdown",
                        "query": queries[0],
                        "frozen": [],
                        "text": "南泉馆提供旧报纸浏览。",
                    },
                )
                study = post(
                    "flow/retrieval-study",
                    {
                        "name": "手册",
                        "space": space,
                        "execution_id": outcome["execution_id"],
                        "query": queries[0],
                        "round": 1,
                        "competitors": {"固定对照": 1},
                        "required": [TARGET],
                    },
                )
                accepted = post(
                    "flow/feedback",
                    {
                        "space": space,
                        "execution_id": outcome["execution_id"],
                        "action": "accept",
                        "round": 1,
                    },
                )
                shadow = client.get("/api/lab2/home", params={"space": space})
                assert shadow.status_code == 200
                (learning,) = shadow.json()["feedback"]
                assert learning["execution_id"] == outcome["execution_id"]
                assert learning["local_decision"] == accepted["local_decision"]
                assert learning["local_decision"]["observed_candidate_score"] > 0
                assert learning["local_decision"]["retrieval_study_ids"] == [
                    study["study_id"]
                ]
                assert learning["propensity"] is None and learning["actual"] is None
                assert not learning["causal"] and not learning["training"]
                assert "NO_PROPENSITY" in learning["causal_screen"]
                latest = store.read(space, "article", "手册")[0]
                assert (
                    latest["revision"] == 2
                    and latest["body"]["origin"] == origin["origin"]
                )
                training = post("lab2/train", {"space": space, "seed": 42})
                assert store.run_one(lambda rec, pulse: dispatch2(store, rec, pulse))
                (job,) = store.rows(
                    "SELECT status,result FROM geo_studio.jobs WHERE id=:id",
                    id=training,
                )
                assert job["status"] == "done"
                assert job["result"]["business_training_rows"] == 0
                assert len(job["result"]["shadow"]["predictions"]) == 48
                assert not job["result"]["production"]
                learning |= {
                    "shadow_training": {
                        "job": training,
                        "dataset": job["result"]["shadow"]["set"],
                        "business_training_rows": job["result"][
                            "business_training_rows"
                        ],
                        "production": False,
                    }
                }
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
    if target := os.getenv("GEO_SHADOW073_EVIDENCE"):
        assert learning is not None
        Path(target).write_text(
            json.dumps(learning, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    if target := os.getenv("GEO_DOC070_EVIDENCE"):
        Path(target).write_text(
            json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
        )
