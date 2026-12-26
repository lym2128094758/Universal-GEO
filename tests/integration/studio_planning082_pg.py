"""Run exact registered planner choices against one frozen long article."""

import json
import os
from pathlib import Path
from time import perf_counter

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import GLOSS, grant

from geo.build_strategy import fingerprint
from geo.studio.api import studio
from geo.studio.store import Store
from scripts.geo_model002_r2_corpus import checked

ALGORITHMS = (
    "GREEDY",
    "STATIC_CP_SAT",
    "ROLLING_H1",
    "ROLLING_H2",
    "ROLLING_H3",
    "BEAM_SEARCH",
    "MEMOIZED_DP",
    "A_STAR",
    "BRANCH_AND_BOUND",
    "DOCUMENT_H2",
)


def test_long_article_same_edit_budget(db):
    command.upgrade(Config("alembic.ini"), "head")
    case = next(c for c in checked() if c["id"] == "in4")
    owner = case["owner"]
    topic, category = "检修登记卡", "设备台账"
    alias = owner[:2]
    seed = f"# {alias}\n\n{owner}提供{topic}。\n\n"
    source = seed + case["source"]
    assert len(case["source"]) > 10000
    relation = f"{owner}：术语{topic}的上位概念为{category}。"
    space, name = "研究草稿", "长文同预算"
    observations = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(path, body):
            response = client.post("/api/" + path, json=body)
            assert response.status_code == 200, (path, response.text[:220])
            return response.json()

        post(
            "save",
            {
                "space": space,
                "name": name,
                "kind": "article",
                "body": {
                    "name": name,
                    "text": source,
                    "format": "markdown",
                    "frozen": [[len(seed), len(source)]],
                    "query": topic + category,
                },
            },
        )
        for definition in (
            ("entity", alias, owner, f"{alias}的标准全称为{owner}。"),
            (GLOSS, topic, category, relation),
        ):
            evidence = grant(definition)
            post(
                "save",
                {
                    "space": space,
                    "name": evidence["id"],
                    "kind": "knowledge",
                    "body": evidence,
                },
            )

        for algorithm in ALGORITHMS:
            params = {
                "space": space,
                "name": name,
                "revision": 1,
                "queries": [topic + category],
                "strategies": ["STR_CORE_0009", "STR_CORE_0015"],
                "algorithm": algorithm,
                "budget": 2,
                "mode": "多轮动态优化",
            }
            started = perf_counter()
            preview = post("flow/plan", params)
            planned = perf_counter()
            run = post(
                "flow/run",
                {"space": space, "plan": preview["execution_id"], "approve": True},
            )
            finished = perf_counter()
            assert run["counts"]["text_edits"] <= 2 and not run["publication"]
            assert all(r["text"].endswith(case["source"]) for r in run["rounds"])
            assert run["text"].endswith(case["source"])
            assert run["evaluation"]["source_sha256"] == fingerprint(source)
            observations.append(
                {
                    "algorithm": algorithm,
                    "execution_id": run["execution_id"],
                    "body_hash": run["evaluation"]["source_sha256"],
                    "scope_id": run["evaluation"]["scope_id"],
                    "preview_ms": round((planned - started) * 1000, 2),
                    "run_ms": round((finished - planned) * 1000, 2),
                    "preview_search_status": preview["report"]["status"],
                    "preview_search_stop": preview["report"]["stop_reason"],
                    "preview_solver_nodes": preview["report"]["nodes"],
                    "preview_solver_peak_bytes": preview["report"].get("peak_bytes"),
                    "node_unit": (
                        "actual_document_probe"
                        if algorithm == "DOCUMENT_H2"
                        else "proxy_state"
                    ),
                    "orders": [r["operation"] for r in run["rounds"]],
                    "rejected": len(run["rejected"]),
                    "selected": run["best"],
                    "cost": run["evaluation"]["cost"],
                    "score": run["evaluation"]["score"],
                    "verdict": run["verdict"],
                }
            )
        doc = Store(db).read(space, "article", name)[0]
        assert doc["body"]["text"] == source and doc["revision"] == 1
        assert len({r["scope_id"] for r in observations}) == 1
    assert any(
        r["orders"] == ["OP_09A", "OP_15E"] and r["score"] > 0 for r in observations
    ), observations
    if output := os.getenv("GEO_PLAN082_EVIDENCE"):
        Path(output).write_text(
            json.dumps(
                {
                    "source": "FROZEN_SYNTHETIC_LONG_ARTICLE",
                    "characters": len(source),
                    "immutable_body_characters": len(case["source"]),
                    "shared_budget": {"text_steps": 2},
                    "native_solver_time_budgets_differ": True,
                    "observations": observations,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf8",
        )
