from uuid import UUID, uuid4

import httpx
import pytest

from geo.infrastructure.llm.adapter import LLMRequest, Message, Model, ModelError
from geo.infrastructure.llm.authorization import Authorization, request_fingerprint
from geo.infrastructure.llm.budget import BudgetLedger
from geo.infrastructure.llm.openai_compat import OpenAICompatible
from geo.infrastructure.llm.router import Binding, ModelGateway, Router


def test_external_authorization_research_and_revocation(wp04, reviews):
    tenant = wp04.tenants[0]
    project = wp04.project()
    pid = UUID(project["project_id"])
    model = Model(
        provider="fixture",
        name="compat",
        config_version="1",
        external=True,
        catalogue_id="compat",
    )
    calls = []

    def handle(req):
        calls.append(req)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": "fixture"}, "finish_reason": "stop"}
                ],
                "usage": {
                    "prompt_tokens": 4,
                    "completion_tokens": 2,
                    "total_tokens": 6,
                },
            },
        )

    with wp04.db.begin() as db:
        db.exec_driver_sql(
            "UPDATE geo_core.tenants SET allow_external_llm=true WHERE tenant_id=%s",
            (tenant,),
        )
        db.exec_driver_sql(
            "INSERT INTO geo_core.llm_models(llm_model_id,provider_name,snapshot_version) VALUES ('compat','fixture','alias')"
        )
        db.exec_driver_sql(
            "INSERT INTO geo_core.llm_prices VALUES ('compat','fixture-config',2,2,4,now(),NULL,false)"
        )
        db.exec_driver_sql(
            "INSERT INTO geo_core.llm_budget_limits VALUES (%s,false,1,1,1)", (tenant,)
        )
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        gateway = ModelGateway(
            Router(
                {
                    "generation": (
                        Binding(
                            model,
                            OpenAICompatible(
                                model,
                                "https://example.invalid",
                                "fixture",
                                client=client,
                            ),
                        ),
                    )
                }
            ),
            Authorization(wp04.db),
            BudgetLedger(wp04.db),
        )
        for scope in ("case", "research"):
            article = wp04.client.post(
                "/articles/import",
                headers=wp04.headers(scope),
                json=wp04.import_data(project, content=f"fixture {scope}"),
            ).json()["article"]
            material = wp04.client.post(
                "/materials",
                headers=reviews(scope),
                json={
                    "project_id": str(pid),
                    "article_version_id": article["version_id"],
                    "zone_type": "opinion",
                    "corpus_zone": scope,
                    "source_tier": "C",
                    "origin_ref": "fixture",
                    "tier_basis": "fixture",
                    "allow_production_use": True,
                },
            ).json()
            material_id = UUID(material["material_id"])
            req = LLMRequest(
                project_id=pid,
                trace_id=uuid4(),
                task_type="generation",
                max_tokens=10,
                messages=(Message(role="user", content="redacted fixture"),),
                prompt_template_version="fixture",
                material_ids=(material_id,),
            )
            previous = len(calls)
            with pytest.raises(ModelError, match="FORBIDDEN"):
                gateway.generate(tenant, req)
            assert len(calls) == previous
            with wp04.db.begin() as db:
                db.exec_driver_sql(
                    """INSERT INTO geo_core.llm_external_grants
                    (tenant_id,project_id,provider,request_sha256,material_ids,reviewed_by,redacted,expires_at)
                    VALUES (%s,%s,'fixture',%s,%s,'fixture-reviewer',true,now()+interval '1 hour')
                """,
                    (tenant, pid, request_fingerprint(req, model, None), [material_id]),
                )
            if scope == "case":
                assert gateway.generate(tenant, req).model_snapshot_id is None
                assert len(calls) == previous + 1
                response = wp04.client.post(
                    f"/materials/{material_id}/revoke",
                    json={"reason": "fixture"},
                    headers=reviews("revoke"),
                )
                assert response.status_code == 200, response.json()
            previous = len(calls)
            with pytest.raises(ModelError, match="FORBIDDEN"):
                gateway.generate(tenant, req)
            with pytest.raises(ModelError, match="FORBIDDEN"):
                gateway.generate(wp04.tenants[1], req)
            assert len(calls) == previous
    assert len(calls) == 1
    print(
        "WP07 MOCK DEMO | unauthorized/research/revoked transport=0 | approved fixture transport=1"
    )
