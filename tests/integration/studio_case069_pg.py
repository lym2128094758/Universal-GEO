"""Rehearse the retained source without copying the real article into Git."""

import base64
import json
import os
import re
import subprocess
from hashlib import sha256
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from studio_draft30_browser import isolated_studio
from test_sem002_review import QUESTIONS

from geo.studio import api
from geo.studio.store import Store


def test_case001_parity_on_retained_document(db, tmp_path, monkeypatch):
    raw = Path(os.environ["GEO_CASE069_SOURCE"]).read_bytes()
    meta = json.loads(
        Path(os.environ["GEO_CASE069_METADATA"]).read_text(encoding="utf-8-sig")
    )
    assert sha256(raw).hexdigest() == meta["original_sha256"]
    audit_path = Path(os.environ["GEO_CASE069_FROZEN"])
    frozen = []
    for start, end in re.findall(
        r"\[([0-9]+), ([0-9]+)\)\s*\|\s*(?:FROZEN|READ_ONLY)",
        audit_path.read_text(encoding="utf8"),
    ):
        frozen.append(
            [
                len(raw[: int(start)].decode("utf-8-sig")),
                len(raw[: int(end)].decode("utf-8-sig")),
            ]
        )
    assert len(frozen) > 1 and all(a < b for a, b in frozen)
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(api, "ROOT", tmp_path)
    shop = Store(db)
    space, name = "研究草稿", "授权本机案例"
    questions = [q for q, _ in QUESTIONS]
    with TestClient(api.studio(db, workers=0), base_url="http://127.0.0.1") as client:

        def post(path, body):
            result = client.post("/api/" + path, json=body)
            assert result.status_code == 200, (path, result.status_code)
            return result.json()

        source = post(
            "import",
            {
                "space": space,
                "format": "markdown",
                "data": base64.b64encode(raw).decode(),
            },
        )
        assert source["origin"]["sha256"] == meta["original_sha256"]
        article = source | {
            "name": name,
            "frozen": frozen,
            "query": questions[0],
            "queries": questions,
        }
        assert (
            post(
                "save",
                {"kind": "article", "space": space, "name": name, "body": article},
            )
            == 1
        )
        before = post(
            "deep3",
            {
                "text": article["text"],
                "format": "markdown",
                "industry": "教育",
                "queries": questions,
            },
        )
        rows = []
        for index, query in enumerate(questions, 1):
            plan = post(
                "flow/plan",
                {
                    "space": space,
                    "name": name,
                    "revision": 1,
                    "queries": [query],
                    "strategies": [],
                    "algorithm": "AUTO",
                    "budget": 5,
                    "mode": "多轮动态优化",
                },
            )
            run = post(
                "flow/run",
                {"space": space, "plan": plan["execution_id"], "approve": True},
            )
            assert run["publication"] is False and run["revision"] == 1
            rows.append(
                {
                    "index": index,
                    "run_id": run["execution_id"],
                    "source_sha256": run["evaluation"]["source_sha256"],
                    "result": run["verdict"],
                    "plan_actions": len(plan["actions"]),
                    "selected_round": run["best"],
                    "rounds": len(run["rounds"]),
                    "declined": len(run["rejected"]),
                    "candidate_sha256": run["evaluation"]["candidate_sha256"],
                    "coverage_change": run["evaluation"]["score"],
                }
            )
        assert (
            len(shop.read(space, "flow_run")) == 5
            and len(shop.read(space, "article", name, history=True)) == 1
        )
        out = Path(os.environ["GEO_CASE069_OUTPUT"])
        out.mkdir(parents=True, exist_ok=True)
        result = before.get("source_support")
        stripped = []
        if result:
            for j, key in enumerate(result["queries"], 1):
                stripped.append(
                    {
                        "query_index": j,
                        "status": key["status"],
                        "positions": key["support"],
                    }
                )
        (out / "工作台原件与五问.json").write_text(
            json.dumps(
                {
                    "article_sha256": meta["original_sha256"],
                    "protected_ranges": frozen,
                    "source_support": stripped,
                    "runs": rows,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf8",
        )
        assert result
        assert [len(result["queries"][i]["support"]) for i in (2, 3)] == [3, 6]
        span_keys = set()
        for idx in (2, 3):
            hit = result["queries"][idx]
            assert hit["status"] == "SUPPORTED"
            for entry in hit["support"]:
                a, b = entry["start"], entry["end"]
                assert (
                    sha256(article["text"][a:b].encode()).hexdigest() == entry["sha256"]
                )
                assert entry["authorization"] == "NOT_APPROVED"
                span_keys.add(tuple(entry["article_utf8_bytes"]))
        assert len(span_keys) == 9

    if node := os.getenv("GEO_BROWSER_NODE"):
        with isolated_studio(db, tmp_path, monkeypatch) as site:
            subprocess.run(
                [node, "scripts/studio_case069.cjs", site, str(out)],
                timeout=55,
                check=True,
            )
