"""Actual BM25 and optional installed BGE-M3 against a disposable database."""

import json
import os
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.build_verify import verify
from geo.studio.api import studio
from geo.studio.store import Store

NAME = "阅览规则"
SPACE = "研究草稿"
QUERY = "图书馆借阅需要借阅证吗？"
REQUIRED = "图书馆借阅需要出示借阅证。"
PASSAGE = "材料归还时须保持完好。" + "开放区设有咨询台和书架，读者请留意现场指引。" * 9
BASE = REQUIRED + PASSAGE
ALT = REQUIRED + "\n" + PASSAGE


def test_paired_retrieval_after_saved_flow_run(db):
    command.upgrade(Config("alembic.ini"), "head")
    shop = Store(db)
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:
        for name, body in [
            (NAME, BASE),
            ("临近馆借阅提示", "邻馆的图书馆借阅需要出示预约凭证。请核对借阅证。"),
            ("另一来源同句", REQUIRED),
        ]:
            article = {
                "name": name,
                "text": body,
                "format": "markdown",
                "query": QUERY,
                "frozen": [],
            }
            response = client.post(
                "/api/save",
                json={"space": SPACE, "kind": "article", "name": name, "body": article},
            )
            assert response.status_code == 200
        plan = client.post(
            "/api/flow/plan",
            json={
                "space": SPACE,
                "name": NAME,
                "revision": 1,
                "queries": [QUERY],
                "strategies": [],
                "budget": 2,
                "algorithm": "AUTO",
                "mode": "多轮动态优化",
            },
        ).json()
        live = client.post(
            "/api/flow/run",
            json={"space": SPACE, "plan": plan["execution_id"], "approve": True},
        )
        assert live.status_code == 200
        run = live.json()
        request = {
            "space": SPACE,
            "name": NAME,
            "execution_id": run["execution_id"],
            "round": 0,
            "query": QUERY,
            "competitors": {"临近馆借阅提示": 1, "另一来源同句": 1},
            "required": [REQUIRED, REQUIRED],
        }
        route = "/api/flow/retrieval-study"
        original = client.post(route, json=request)
        assert original.status_code == 200, original.text
        result = original.json()
        assert result["required_count"] == 1
        assert all(v == 0 for v in result["delta_context_budget"]["bm25"].values())
        assert (
            result["delta_context_budget"]["rrf"] is None
            and result["delta_context_budget"]["reranker"] is None
        )
        by_id = {
            "space": SPACE,
            "name": NAME,
            "execution_id": run["execution_id"],
            "study_id": result["study_id"],
        }
        assert client.get(route, params=by_id).json() == result
        assert (
            client.get(route, params=by_id | {"space": "离线示例"}).status_code == 403
        )
        assert (
            client.post(route, json=request | {"query": "任意额外查询"}).status_code
            == 422
        )
        assert (
            client.post(
                route, json=request | {"required": ["源文没有这句。"]}
            ).status_code
            == 422
        )
        assert (
            client.post(
                route, json=request | {"competitors": {"临近馆借阅提示": 999}}
            ).status_code
            == 403
        )
        stale = shop.read(SPACE, "flow_run", run["execution_id"])[0]["body"]
        alternate = str(uuid4())
        # Reflow a verified same-text control to exercise a non-zero packing delta.
        assert verify(BASE, ALT)["status"] == "PASS"
        shop.save(
            SPACE,
            "flow_run",
            alternate,
            stale
            | {
                "execution_id": alternate,
                "rounds": [
                    {"text": ALT, "verdict": "PASS"},
                    {"text": ALT, "verdict": "BLOCKED"},
                ],
            },
        )
        observed = client.post(
            route,
            json=request
            | {
                "execution_id": alternate,
                "round": 1,
                "dense": os.getenv("GEO_RETRIEVAL075_DENSE") == "1",
            },
        )
        assert observed.status_code == 200, observed.text
        compared = observed.json()
        assert (
            compared["observed_platform"]
            is compared["actual_cost"]
            is compared["causal_gain"]
            is None
        )
        assert compared["candidate_sha256"] != compared["baseline_sha256"]
        assert compared["delta_top5"]["bm25"] == 0
        assert compared["delta_context_budget"]["bm25"]["120"] == 1
        assert compared["delta_context_budget"]["bm25"]["2048"] == 0
        if os.getenv("GEO_RETRIEVAL075_DENSE") == "1":
            assert all(
                compared["methods"][k]["status"] == "MEASURED"
                for k in ("bm25", "bge_m3_pgvector", "rrf")
            )
            assert compared["provenance"]["index_snapshot"]
        assert (
            client.post(
                route, json=request | {"execution_id": alternate, "round": 2}
            ).status_code
            == 403
        )
        assert (
            client.get(route, params=by_id | {"execution_id": alternate}).status_code
            == 403
        )
        assert len(shop.read(SPACE, "article", NAME, history=True)) == 1
        if out := os.getenv("GEO_RETRIEVAL075_OUT"):
            Path(out).write_text(
                json.dumps(
                    {"actual_no_op": result, "synthetic_reordering_control": compared},
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf8",
            )
