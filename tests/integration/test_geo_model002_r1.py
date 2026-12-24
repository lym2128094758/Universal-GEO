"""Exercise R1 using real data stores and an intercepted provider, with no external HTTP."""

import json

import httpx
from sqlalchemy import text

from geo.generation import open_slots
from geo.infrastructure.llm.attempt_journal import AttemptJournal
from geo.infrastructure.llm.inkstone import BASE_URL, KEY_ENV, PILOT_MODEL
from geo.infrastructure.llm.openai_compat import OpenAICompatible
from geo.infrastructure.storage.config import open_store
from scripts.geo_model002_r1_corpus import checked_cases
from scripts.geo_model002_r1_run import (
    TENANT,
    case_setup,
    offers,
    pilot_session,
    research_gateway,
    retained_query,
    run_offer,
)


def test_r1_two_real_contract_slots_preserve_novel_review_candidate(
    db,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setenv(KEY_ENV, "test-r1-synthetic-credential")
    monkeypatch.setenv("GEO_INTERN_MODEL", PILOT_MODEL)
    monkeypatch.setenv("GEO_INTERN_BASE_URL", BASE_URL)
    case = next(row for row in checked_cases() if row["id"] == "r1-ind-01")
    query = case["questions"][0]
    observed = []

    async def simulated_http(adapter, request, schema, timeout):
        payload = json.loads(request.messages[1].content)
        observed.append(payload)
        key, before = next(iter(payload["target_blocks"].items()))
        action = payload["allowed_action"]
        value = (
            "摘要：" + case["fact_inventory"][0]
            if action == "insert_after"
            else before + "先完成现场资料核对。"
        )
        return httpx.Response(
            200,
            json={
                "model": PILOT_MODEL,
                "id": "r1-fixture-response",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "content": json.dumps(
                                {
                                    "plan_id": payload["plan_id"],
                                    "edits": [
                                        {
                                            "block_id": key,
                                            "action": action,
                                            "new_text": value,
                                        }
                                    ],
                                    "self_check_frozen_intact": True,
                                    "cited_fact_ids": [],
                                },
                                ensure_ascii=False,
                            )
                        },
                    }
                ],
                "usage": {"prompt_tokens": 1240, "completion_tokens": 65},
            },
        )

    monkeypatch.setattr(OpenAICompatible, "_post", simulated_http)
    with pilot_session(db, tmp_path / "objects") as session:
        policy, source, _ = case_setup(session, case)
        query_id = retained_query(session, case["id"] + ":q1", query)
        store = open_store(TENANT)
        (option,) = offers(
            session,
            store,
            policy,
            policy.original,
            query_id,
            query,
            tmp_path,
            (open_slots.MODE,),
        )
        assert {s["operation_id"] for s in option["plan"]["slots"]} == {
            "OP_01A",
            "OP_02B",
        }, option.get("error")
        with session.scoped(policy.project) as conn:
            query_bound = text(
                "SELECT geo_core.matches_pilot002_query(:project,:query,:raw,now())"
            )
            bindings = {
                "project": policy.project,
                "query": query_id,
                "raw": query["query"],
            }
            assert conn.scalar(query_bound, bindings) is True
            assert conn.scalar(query_bound, bindings | {"raw": "另一问题"}) is False
        live = research_gateway(
            session,
            policy.project,
            tmp_path,
            AttemptJournal(tmp_path / "dispatch.sqlite3"),
        )
        output = run_offer(
            session,
            store,
            policy,
            case,
            query,
            option,
            source,
            live,
            tmp_path,
            case["source"],
        )
        assert len(observed) == 2, output
        assert all("approved_variants" not in request for request in observed)
        assert output["receipt"]["candidate_version_id"]
        assert "先完成现场资料核对。" in output["text"]
        assert output["verification"]["deterministic_status"] == "REVIEW_REQUIRED"
        assert output["can_continue"] is False
        assert (
            run_offer(
                session,
                store,
                policy,
                case,
                query,
                option,
                source,
                live,
                tmp_path,
                case["source"],
            )
            == output
        )
        with session.engine.connect() as conn:
            assert (
                conn.scalar(
                    text("SELECT count(*) FROM geo_core.cost_ledger WHERE NOT is_mock")
                )
                == 2
            )
