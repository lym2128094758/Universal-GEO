"""R4A-R1 evidence and transport acceptance in the disposable database."""

import json
from uuid import UUID

import httpx
import pytest
from sqlalchemy import text
from test_r4a_semantic import CASES, decide, mock_factory, prepare, save
from test_wp11_plans import actor, build, review
from test_wp12_generation import post

from geo.generation.generation_models import RESPONSE_SCHEMA
from geo.generation.prompts import make_request
from geo.generation.semantic_templates import variants
from geo.infrastructure.llm.adapter import Capabilities, Model
from geo.infrastructure.llm.authorization import request_fingerprint
from geo.infrastructure.llm.mock import MockLLMProviderAdapter
from geo.infrastructure.llm.openai_compat import OpenAICompatible
from geo.verification.fact_gate import clauses, compare

_ = actor


@pytest.mark.parametrize("legacy", [True, False])
def test_original_abnormalities_and_new_candidates(wp04, actor, monkeypatch, legacy):
    source, state, headers, base = prepare(wp04, actor)
    state.wp12_mock_provider_factory = mock_factory()
    captures = []
    original = MockLLMProviderAdapter.generate

    def capture(self, request, schema, timeout):
        response = original(self, request, schema, timeout)
        captures.append(
            {
                "request": request.model_dump(mode="json"),
                "response": response.model_dump(mode="json"),
            }
        )
        return response

    monkeypatch.setattr(MockLLMProviderAdapter, "generate", capture)
    rows = {}
    for suffix, query, body in [CASES[i] for i in (0, 1, 4)]:
        key = f"{legacy}-{suffix}"
        report = decide(
            wp04, headers, base | {"semantic_legacy_replay": legacy}, key, query
        )
        plan = build(wp04, report).json()
        if suffix == "0002" and not legacy:
            assert report["action"] == "NO_OP"
            assert not plan["slots"]
            assert (
                "R4A_R1_NON_DUPLICATING_SUMMARY_UNAVAILABLE"
                in report["rejection_reasons"]["STR_CORE_0002"]
            )
            rows[key] = {
                "source": source,
                "decision": report,
                "plan": plan,
                "disposition": "NO_OP",
            }
            continue
        assert (
            review(wp04, report, plan, headers(key + "-review", 1)).status_code == 200
        )
        reply = post(wp04, report, plan, headers(key + "-generate"))
        assert reply.status_code == 200, reply.json()
        receipt = reply.json()
        patch = receipt["patches"][0]
        version = receipt["candidate_version_id"]
        diff = wp04.client.get(
            f"/article-versions/{version}/diff",
            params={"project_id": base["project_id"]},
            headers=headers(key + "-diff"),
        ).json()
        checked = wp04.client.post(
            f"/article-versions/{version}/verify",
            json={"project_id": base["project_id"]},
            headers=headers(key + "-qa", 1),
        )
        assert checked.status_code == 200, checked.json()
        qa = checked.json()
        assert not qa["overall_pass"] and qa["frozen_blocks_intact"]
        assert (qa["deterministic_status"] == "BLOCKED") == (
            legacy and suffix == "0014"
        )
        if suffix == "0014" and not legacy:
            assert qa["deterministic_status"] == "PASS"
        if suffix == "0001":
            assert patch["after"].count(body.split("。")[1]) == (2 if legacy else 1)
        assert diff["before"] == source
        updated = diff["after"].encode()
        start = patch["original_byte_start"]
        assert (
            updated[:start]
            + patch["before"].encode()
            + updated[start + len(patch["after"].encode()) :]
            == source.encode()
        )
        rows[key] = {
            "source": source,
            "decision": report,
            "plan": plan,
            "transport": captures[-1],
            "receipt": receipt,
            "diff": diff,
            "wp13": qa,
            "fact_gate_raw": {
                "before": clauses(patch["before"]),
                "after": clauses(patch["after"]),
                "codes": [
                    f.code for f in compare(patch["before"], patch["after"], "fixture")
                ],
            },
        }
    save(f"异常候选-{'before' if legacy else 'after'}_Mock.json", rows)


@pytest.mark.parametrize("revoke_during_response", [False, True])
def test_external_route_no_network_authority_budget_and_receipt(
    wp04, actor, reviews, monkeypatch, tmp_path, revoke_during_response
):
    _exercise_external(
        wp04, actor, reviews, monkeypatch, tmp_path, revoke_during_response
    )


@pytest.mark.parametrize("revoke_during_response", [False, True])
def test_inkstone_mock_transport_reuses_real_wp12_and_wp13(
    wp04, actor, reviews, monkeypatch, tmp_path, revoke_during_response
):
    _exercise_external(
        wp04,
        actor,
        reviews,
        monkeypatch,
        tmp_path,
        revoke_during_response,
        inkstone=True,
    )


def _exercise_external(
    wp04,
    actor,
    reviews,
    monkeypatch,
    tmp_path,
    revoke_during_response,
    *,
    inkstone=False,
):
    provider = "intern_inkstone" if inkstone else "deepseek"
    url = (
        "https://discovery-api.intern-ai.org.cn/v1"
        if inkstone
        else "https://api.deepseek.com"
    )
    catalogue = f"{provider}:fixture-alias" if inkstone else "r4a-r1-fixture"
    key_env = "GEO_INTERN_API_KEY" if inkstone else "GEO_R4A_R1_TEST_KEY"
    unit = "INK_POINT" if inkstone else "CNY"
    _, _, headers, base = prepare(wp04, actor)
    tenant, project = wp04.tenants[0], UUID(base["project_id"])
    report = decide(
        wp04, headers, base | {"semantic_legacy_replay": False}, "external", "检修对象"
    )
    plan = build(wp04, report).json()
    slot = plan["slots"][0]
    assert review(wp04, report, plan, headers("approve-external", 1)).status_code == 200
    m = wp04.client.post(
        "/materials",
        headers=reviews("external-material"),
        json={
            "project_id": str(project),
            "article_version_id": base["article_version_id"],
            "zone_type": "opinion",
            "corpus_zone": "case",
            "source_tier": "C",
            "origin_ref": "isolated hypothetical fixture",
            "tier_basis": "fixture",
            "allow_production_use": True,
        },
    )
    assert m.status_code == 201, m.json()
    material = UUID(m.json()["material_id"])

    model = Model(
        provider=provider,
        name="fixture-alias",
        config_version="test-r4a-r1",
        external=True,
        catalogue_id=catalogue,
        capabilities=Capabilities(
            json_mode="prompt" if inkstone else "object",
            max_context=32768,
        ),
    )
    config = tmp_path / "route.json"
    config.write_text(
        json.dumps(
            {
                "models": {
                    "one": {
                        "model": model.model_dump(mode="json"),
                        "endpoint": url,
                        "key_env": key_env,
                        "thinking": None if inkstone else "disabled",
                    }
                },
                "routes": {"generation": ["one"]},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv(key_env, "fixture")
    if inkstone:
        monkeypatch.setenv("GEO_INTERN_BASE_URL", url)
        monkeypatch.setenv("GEO_INTERN_MODEL", model.name)
    monkeypatch.delenv("GEO_WP12_EXTERNAL_CONFIG", raising=False)
    monkeypatch.delenv("GEO_WP12_EXTERNAL_PROJECTS", raising=False)
    wire = []
    response_text = json.dumps(
        {
            "plan_id": plan["plan"]["plan_id"],
            "edits": [
                {
                    "block_id": slot["target_block_ids"][0],
                    "action": "replace",
                    "new_text": variants(slot["strategy_id"], CASES[4][2])[0],
                }
            ],
            "cited_fact_ids": [],
            "self_check_frozen_intact": True,
        },
        ensure_ascii=False,
    )

    def handler(request):
        assert str(request.url) == url + "/chat/completions"
        wire.append(json.loads(request.content))
        if revoke_during_response:
            with wp04.db.begin() as db:
                db.exec_driver_sql(
                    "UPDATE geo_core.llm_external_grants SET revoked_at=clock_timestamp() WHERE project_id=%s",
                    (project,),
                )
        return httpx.Response(
            200,
            json={
                "id": "fixture-transport-id",
                "model": model.name,
                "choices": [
                    {"message": {"content": response_text}, "finish_reason": "stop"}
                ],
                "usage": {
                    "prompt_tokens": 57,
                    "completion_tokens": 28,
                    "total_tokens": 85,
                    **({} if inkstone else {"prompt_cache_hit_tokens": 0}),
                },
            },
        )

    async def mock_http(self, request, schema, timeout):
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), trust_env=False
        ) as client:
            return await client.post(
                self.url,
                headers=self.headers,
                json=self._body(request, schema),
                timeout=timeout,
            )

    monkeypatch.setattr(OpenAICompatible, "_post", mock_http)
    payload = {
        "project_id": str(project),
        "plan_id": plan["plan"]["plan_id"],
        "expected_plan_hash": plan["plan_hash"],
        "external_material_id": str(material),
    }

    def call(key):
        return wp04.client.post(
            f"/optimization-runs/{report['decision_id']}/generate",
            json=payload,
            headers=headers(key),
        )

    assert call("disabled").status_code == 409
    monkeypatch.setenv("GEO_WP12_EXTERNAL_CONFIG", str(config))
    monkeypatch.setenv("GEO_WP12_EXTERNAL_PROJECTS", f"{tenant}/{project}")
    assert call("ungranted").json()["code"] == "ERR_TENANT_FORBIDDEN"
    assert not wire
    outbound = make_request(plan, slot, {slot["target_block_ids"][0]: CASES[4][2]}, {})
    outbound = outbound.model_copy(
        update={"model": model.name, "material_ids": (material,)}
    )
    with wp04.db.begin() as db:
        db.exec_driver_sql(
            "UPDATE geo_core.tenants SET allow_external_llm=true WHERE tenant_id=%s",
            (tenant,),
        )
        db.exec_driver_sql(
            "INSERT INTO geo_core.llm_models(llm_model_id,provider_name,snapshot_version) VALUES (%s,%s,'alias')",
            (catalogue, provider),
        )
        db.exec_driver_sql(
            "INSERT INTO geo_core.llm_prices VALUES (%s,'fixture',1,2,4,now(),NULL,false,%s)",
            (catalogue, unit),
        )
        db.exec_driver_sql(
            """INSERT INTO geo_core.llm_external_grants
               (tenant_id,project_id,provider,request_sha256,material_ids,reviewed_by,redacted,expires_at)
               VALUES (%s,%s,%s,%s,%s,'independent-isolated-fixture',true,now()+interval '1 hour')""",
            (
                tenant,
                project,
                provider,
                request_fingerprint(outbound, model, RESPONSE_SCHEMA),
                [material],
            ),
        )
    assert call("no-budget").json()["code"] == "ERR_BUDGET_EXHAUSTED"
    assert not wire
    with wp04.db.begin() as db:
        if inkstone:
            db.exec_driver_sql(
                "INSERT INTO geo_core.llm_budget_limits VALUES (%s,false,NULL,NULL,NULL,'INK_POINT',1,1,1)",
                (tenant,),
            )
        else:
            db.exec_driver_sql(
                "INSERT INTO geo_core.llm_budget_limits VALUES (%s,false,1,1,1)",
                (tenant,),
            )
    ran = call("transport")
    if revoke_during_response:
        assert ran.status_code == 409 and ran.json()["code"] == "ERR_TENANT_FORBIDDEN"
        assert len(wire) == 1
        assert call("revoked").json()["code"] == "ERR_TENANT_FORBIDDEN"
        assert len(wire) == 1
        with wp04.db.connect() as db:
            assert (
                db.scalar(
                    text(
                        "SELECT count(*) FROM geo_core.article_versions WHERE origin_type='system_generated'"
                    )
                )
                == 0
            )
            assert (
                db.scalar(
                    text(
                        "SELECT count(*) FROM geo_core.cost_ledger WHERE status='settled' AND NOT is_mock"
                    )
                )
                == 1
            )
        save(
            f"{provider}-模拟响应期间撤权.json"
            if inkstone
            else "模拟响应期间撤权.json",
            {
                "transport_calls": len(wire),
                "external_requests": 0,
                "candidate_created": False,
                "result": ran.json(),
            },
        )
        return
    assert ran.status_code == 200, ran.json()
    receipt = ran.json()
    assert receipt["candidate_version_id"] and not receipt["is_mock"]
    assert not receipt["publication_eligible"]
    assert receipt["result"]["token_in"] == 57 and receipt["result"]["token_out"] == 28
    assert len(wire) == 1
    if inkstone:
        assert "thinking" not in wire[0] and "response_format" not in wire[0]
        assert receipt["result"]["api_cost_cny"] == 0
        attempt = receipt["calls"][0]["attempts"][0]
        assert attempt["billing_unit"] == "INK_POINT"
        assert float(attempt["charged_ink_points"]) == 0.000226
    else:
        assert receipt["result"]["api_cost_cny"] > 0
        assert wire[0]["thinking"] == {"type": "disabled"}
    assert "现场工作" not in json.dumps(wire[0], ensure_ascii=False)
    qa = wp04.client.post(
        f"/article-versions/{receipt['candidate_version_id']}/verify",
        json={"project_id": str(project)},
        headers=headers("external-qa", 1),
    )
    assert qa.status_code == 200 and qa.json()["deterministic_status"] == "PASS", (
        qa.json()
    )
    with wp04.db.begin() as db:
        settled = (
            db.execute(
                text(
                    "SELECT status, charged_cny, usage_json FROM geo_core.cost_ledger WHERE NOT is_mock"
                )
            )
            .mappings()
            .one()
        )
        db.exec_driver_sql(
            "UPDATE geo_core.llm_external_grants SET revoked_at=clock_timestamp() WHERE project_id=%s",
            (project,),
        )
    # Revocation must prevent dispatch. Replaying a stored success requires no new provider request.
    replay = call("after-revoke")
    assert len(wire) == 1
    save(
        f"{provider}-真实适配器_MockTransport.json"
        if inkstone
        else "真实适配器_MockTransport.json",
        {
            "http_external_requests": 0,
            "provider": provider,
            "mock_transport_calls": len(wire),
            "request": wire[0],
            "response_content": response_text,
            "receipt": receipt,
            "ledger": dict(settled),
            "wp13": qa.json(),
            "after_revoke_status": replay.status_code,
        },
    )
