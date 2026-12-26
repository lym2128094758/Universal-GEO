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

from geo.build_verify import verify
from geo.studio import api
from geo.studio.lab2 import dispatch2
from geo.studio.store import Store
from geo.verification.evidence_alignment import lexical_form, propositions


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
        if destination := os.getenv("GEO_CASE074_OUTPUT"):
            result = run_linked_case(post, client, shop, space, article, before)
            Path(destination).write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8"
            )

    if node := os.getenv("GEO_BROWSER_NODE"):
        with isolated_studio(db, tmp_path, monkeypatch) as site:
            subprocess.run(
                [
                    node,
                    "scripts/studio_case069.cjs",
                    site,
                    str(out),
                    "linked" if os.getenv("GEO_CASE074_OUTPUT") else "",
                ],
                timeout=55,
                check=True,
            )


def run_linked_case(post, client, shop, space, article, diagnosis):
    name = article["name"]
    questions = article["queries"]
    post(
        "save",
        {
            "space": space,
            "name": "固定合成对照",
            "kind": "article",
            "body": {
                "name": "固定合成对照",
                "format": "markdown",
                "text": "# 校内活动\n\n本社团提供图书交换及手工活动。",
                "query": "",
                "frozen": [],
            },
        },
    )
    proposal = post(
        "flow/plan",
        {
            "space": space,
            "name": name,
            "revision": 1,
            "queries": questions,
            "strategies": [],
            "algorithm": "DOCUMENT_H2",
            "budget": 5,
            "mode": "多轮动态优化",
        },
    )
    run = post(
        "flow/run",
        {"space": space, "plan": proposal["execution_id"], "approve": True},
    )
    assert run["verdict"] == "NO_OP" and run["best"] == 0, (
        run["verdict"],
        run["best"],
    )
    assert (
        run["queries"] == questions
        and run["text"] == run["original"] == article["text"]
    )
    assert run["experiment_id"] == proposal["execution_id"] and not run["publication"]
    original_gate = verify(article["text"], run["text"], frozen=article["frozen"])
    assert original_gate["status"] == "PASS"
    complete = []
    position = 0
    for line in article["text"].splitlines(keepends=True):
        cursor = 0
        for assertion in propositions(line):
            start = line.index(assertion, cursor)
            cursor = start + len(assertion)
            complete.append((position + start, position + cursor, assertion))
        position += len(line)
    studies = []
    for index in (2, 3):
        locations = diagnosis["source_support"]["queries"][index]["support"]
        whole_sentences = []
        for part in locations:
            overlapping = [
                (start, end, claim)
                for start, end, claim in complete
                if start < part["end"] and part["start"] < end
            ]
            assert overlapping, (index, part["start"], part["end"])
            whole_sentences.extend(overlapping)
        statements = list(
            {lexical_form(claim): claim for _, _, claim in whole_sentences}.values()
        )
        pair = post(
            "flow/retrieval-study",
            {
                "space": space,
                "name": name,
                "execution_id": run["execution_id"],
                "round": 0,
                "query": questions[index],
                "competitors": {"固定合成对照": 1},
                "required": statements,
            },
        )
        assert pair["required_count"] == len(statements)
        assert set(pair["delta_context_budget"]["bm25"].values()) == {0}
        studies.append(
            {
                "study_id": pair["study_id"],
                "question_index": index + 1,
                "binding_count": len(locations),
                "complete_assertion_count": len(statements),
                "assertion_positions": sorted(
                    {(start, end) for start, end, _ in whole_sentences}
                ),
                "support_uuids": [p["evidence_id"] for p in locations],
                "budget_delta": pair["delta_context_budget"]["bm25"],
            }
        )
    review = post(
        "flow/feedback",
        {
            "space": space,
            "execution_id": run["execution_id"],
            "action": "reject",
            "round": 0,
        },
    )
    assert review["result_revision"] == 1
    assert set(review["local_decision"]["retrieval_study_ids"]) == {
        study["study_id"] for study in studies
    }
    assert len(shop.read(space, "article", name, history=True)) == 1
    response = client.get("/api/lab2/home", params={"space": space})
    assert response.status_code == 200
    (event,) = response.json()["feedback"]
    assert event["execution_id"] == run["execution_id"]
    assert not event["training"] and not event["causal"] and event["actual"] is None
    job_id = post("lab2/train", {"space": space, "seed": 42})
    assert shop.run_one(lambda job, pulse: dispatch2(shop, job, pulse))
    (job,) = shop.rows(
        "SELECT status,result FROM geo_studio.jobs WHERE id=:id", id=job_id
    )
    assert job["status"] == "done" and job["result"]["business_training_rows"] == 0
    assert all(not r["enabled"] for r in job["result"]["quarantine"])
    return {
        "version": run["revision"],
        "source_sha256": article["origin"]["sha256"],
        "frozen_span_count": len(article["frozen"]),
        "queries": len(questions),
        "article_id": run["article_id"],
        "execution_id": run["execution_id"],
        "plan_id": run["experiment_id"],
        "decisions": run["decision_trace"],
        "original_verification": original_gate["status"],
        "checkpoint": run["best"],
        "safe_rounds": len(run["rounds"]),
        "rejected_rounds": len(run["rejected"]),
        "local_evidence_delta": run["evaluation"]["score"],
        "paired_retrieval": studies,
        "review": {
            "revision": review["result_revision"],
            "accepted_checkpoint": review["local_decision"]["accepted_checkpoint"],
            "usage": event["usage"],
            "causal_status": event["causal_screen"],
        },
        "shadow_job_id": job_id,
        "shadow_test_predictions": len(job["result"]["shadow"]["predictions"]),
        "quarantined_candidates": len(job["result"]["quarantine"]),
        "business_training_rows": job["result"]["business_training_rows"],
        "publication": False,
    }
