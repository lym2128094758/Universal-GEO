"""Compare real independently checked document transitions with shared budgets."""

import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import ALIAS, GLOSS, TAIL, grant
from test_scope_operations068_pg import EXTRA

from geo.build_planning.search import ALGORITHMS
from geo.studio.api import studio

TERMS = (
    ("预约卡", "借阅凭证"),
    ("资料袋", "归档容器"),
    ("导览册", "访问向导"),
    ("咨询簿", "登记记录"),
)
SOURCE = (
    "# 南坪\n\n"
    + "\n\n".join(f"南坪书房提供{alias}。" for alias, _ in TERMS)
    + TAIL
    + EXTRA
)
QUERIES = [alias + value for alias, value in TERMS]


def test_real_horizons_share_limits_and_keep_verified_paths(db):
    command.upgrade(Config("alembic.ini"), "head")
    results = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(route, data, status=200):
            response = client.post("/api/" + route, json=data)
            assert response.status_code == status, (route, response.text[:400])
            return response.json()

        space, title = "document096", "档案指南"
        post("projects", {"name": space})
        source = {
            "name": title,
            "format": "markdown",
            "query": QUERIES[0],
            "text": SOURCE,
            "frozen": [],
        }
        post("save", {"space": space, "kind": "article", "name": title, "body": source})
        facts = [ALIAS] + [
            (GLOSS, alias, value, f"南坪书房：术语{alias}的上位概念为{value}。")
            for alias, value in TERMS
        ]
        for fact in map(grant, facts):
            post(
                "save",
                {"space": space, "kind": "knowledge", "name": fact["id"], "body": fact},
            )
        common = {
            "space": space,
            "name": title,
            "revision": 1,
            "queries": QUERIES,
            "strategies": ["STR_CORE_0009", "STR_CORE_0015"],
            "budget": 5,
            "mode": "多轮动态优化",
            "runtime_ms": 8000,
            "node_budget": 80,
            "edit_budget": 150,
        }

        def run(algorithm, **limits):
            params = common | {"algorithm": algorithm} | limits
            plan = post("flow/plan", params)
            report = post(
                "flow/run",
                {"space": space, "plan": plan["execution_id"], "approve": True},
            )
            return plan, report

        for algorithm in (*ALGORITHMS, "DOCUMENT_H2", "DOCUMENT_H3", "DOCUMENT_H5"):
            plan, report = run(algorithm)
            assert report["counts"]["simulated_nodes"] <= common["node_budget"]
            assert (
                report["evaluation"]["cost"]["kept_path_edit_characters"]
                <= common["edit_budget"]
            )
            assert not report["publication"]
            assert all(c["verdict"] == "PASS" for c in report["rounds"])
            row = {
                "method": algorithm,
                "budget_steps": 5,
                "shared_time_ms": 8000,
                "shared_nodes": 80,
                "shared_edit_characters": 150,
                "root_actions": [a["operation"] for a in plan["actions"]],
                "safe_operations": [r["operation"] for r in report["rounds"]],
                "kept": report["best"],
                "score": report["evaluation"]["score"],
                "nodes": report["counts"]["simulated_nodes"],
                "kept_edit_characters": report["evaluation"]["cost"][
                    "kept_path_edit_characters"
                ],
                "elapsed_ms": report["runtime"]["elapsed_ms"],
            }
            results.append(row)
            if algorithm == "DOCUMENT_H5":
                assert all(r.get("state_measurements") for r in report["rounds"])
                assert any(
                    d["stop_reason"] == "VERIFIED_PATH_REPLAY"
                    for d in report["decision_trace"]["decisions"]
                )
                assert (
                    plan["report"]["horizon"] == 5
                    and plan["report"]["optimal"] is False
                )
                assert any(
                    len(p["path"]) == 5
                    and p.get("verification") == "PASS"
                    and "state" in p
                    for p in plan["report"]["probes"]
                ), (
                    row,
                    [
                        (p["path"], p["evaluation_status"])
                        for p in plan["report"]["probes"]
                    ],
                )
                assert row["safe_operations"] == ["OP_09A"] + ["OP_15E"] * 4, row
                assert row["kept"] == 5 and row["score"] > 0
                assert [x["before"] for x in report["rounds"][1:]] == [
                    x["text"] for x in report["rounds"][:-1]
                ]
        for arm, limits in (
            ("wall-only", {"runtime_ms": 1800, "node_budget": 0, "edit_budget": 0}),
            ("node-only", {"runtime_ms": 0, "node_budget": 30, "edit_budget": 0}),
            ("cost-only", {"runtime_ms": 0, "node_budget": 0, "edit_budget": 60}),
        ):
            for method in ("GREEDY", "STATIC_CP_SAT", "ROLLING_H2", "DOCUMENT_H5"):
                _, report = run(method, **limits)
                nodes = report["counts"]["simulated_nodes"]
                cost = report["evaluation"]["cost"]["kept_path_edit_characters"]
                assert not limits["node_budget"] or nodes <= limits["node_budget"]
                assert not limits["edit_budget"] or cost <= limits["edit_budget"]
                results.append(
                    {
                        "axis": arm,
                        "method": method,
                        "scope_id": report["evaluation"]["scope_id"],
                        "counts": {
                            "visited": nodes,
                            "edits": report["counts"]["text_edits"],
                        },
                        "kept": report["best"],
                        "score": report["evaluation"]["score"],
                        "kept_edit_characters": cost,
                        "runtime": report.get("runtime"),
                        "limits": limits,
                    }
                )
        for hops in (3, 4):
            _, truncated = run("DOCUMENT_H5", budget=hops)
            assert truncated["best"] == hops, [
                r["operation"] for r in truncated["rounds"]
            ]
        _, edit_limited = run("DOCUMENT_H5", edit_budget=3)
        assert edit_limited["best"] == 0 and edit_limited["text"] == SOURCE
        _, node_limited = run("DOCUMENT_H5", node_budget=1)
        assert (
            node_limited["counts"]["simulated_nodes"] == 1
            and node_limited["text"] == SOURCE
        )
        approved, _ = run("DOCUMENT_H5", budget=3)
        first = grant(ALIAS)
        post(
            "save",
            {
                "space": space,
                "kind": "knowledge",
                "name": "撤销资料",
                "body": first | {"revoked": True},
            },
        )
        post(
            "flow/run",
            {"space": space, "plan": approved["execution_id"], "approve": True},
            409,
        )
    if output := os.getenv("GEO_DOCUMENT096_EVIDENCE"):
        Path(output).write_text(
            json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
