"""Real PostgreSQL budget/RLS tests, mock model calls only."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from pydantic import BaseModel

from geo.infrastructure.llm.adapter import (
    Capabilities,
    LLMRequest,
    Message,
    Model,
    ModelError,
    Usage,
)
from geo.infrastructure.llm.authorization import Authorization
from geo.infrastructure.llm.budget import BudgetLedger, Price
from geo.infrastructure.llm.mock import MockLLMProviderAdapter
from geo.infrastructure.llm.router import Binding, ModelGateway, Router


def test_budget_reservation_concurrency_and_duplicate_settlement(wp04):
    project = UUID(wp04.project()["project_id"])
    tenant = wp04.tenants[0]
    caps = Capabilities(max_context=256, max_output=32, streaming=True)
    model = Model(
        provider="mock",
        name="fixture",
        config_version="1",
        catalogue_id="fixture",
        is_mock=True,
        capabilities=caps,
    )
    req = LLMRequest(
        project_id=project,
        trace_id=uuid4(),
        task_type="generation",
        messages=(Message(role="user", content="fixture"),),
        max_tokens=32,
        prompt_template_version="fixture",
        schema_version="fixture-v1",
    )
    with wp04.db.begin() as db:
        db.exec_driver_sql("""INSERT INTO geo_core.llm_models(llm_model_id,provider_name,snapshot_version)
                           VALUES ('fixture','mock','fixture')""")
        db.exec_driver_sql("""INSERT INTO geo_core.llm_prices VALUES
                           ('fixture','test-v1',1,2,4,now(),NULL,true)""")
        db.exec_driver_sql(
            "INSERT INTO geo_core.llm_budget_limits VALUES (%s,true,.000640,.002,.001)",
            (tenant,),
        )
    ledger = BudgetLedger(wp04.db)

    def attempt(_):
        try:
            return ledger.reserve(tenant, req, model)
        except ModelError as exc:
            assert exc.code == "ERR_BUDGET_EXHAUSTED"
            return None

    with ThreadPoolExecutor(2) as pool:
        winners = [
            reservation
            for reservation in pool.map(attempt, range(2))
            if reservation is not None
        ]
    assert len(winners) == 1
    usage = Usage(
        prompt_tokens=256, completion_tokens=32, cached_tokens=0, total_tokens=288
    )
    provider = MockLLMProviderAdapter(model, ["fixture generated"], usage)
    response = provider.generate(req, None, 1)
    assert Price(Decimal(2), Decimal(4), Decimal(1)).charge(usage) == Decimal(".000640")
    ledger.settle(tenant, winners[0], response, "completed")
    ledger.settle(tenant, winners[0], None, "duplicate")
    with pytest.raises(ModelError, match="BUDGET"):
        ledger.reserve(tenant, req, model)
    stats = wp04.client.get("/system/costs", headers=wp04.headers()).json()
    assert stats[0]["attempts"] == 1 and Decimal(stats[0]["settled_cny"]) == Decimal(
        ".000640"
    )
    assert wp04.client.get("/system/costs", headers=wp04.headers(tenant=1)).json() == []
    assert wp04.client.get("/system/costs").status_code == 403
    # Isolate the monthly gate from the daily gate.
    with wp04.db.begin() as db:
        db.exec_driver_sql(
            "UPDATE geo_core.llm_budget_limits SET daily_cny=.002, monthly_cny=.000640"
        )
    with pytest.raises(ModelError, match="BUDGET"):
        ledger.reserve(tenant, req, model)
    print("WP07 MOCK DEMO | daily/monthly budget blocked | costs:", stats)


def test_retry_json_swap_and_stream_cancel_are_accounted(wp04):
    tenant = wp04.tenants[0]
    req = LLMRequest(
        project_id=UUID(wp04.project()["project_id"]),
        trace_id=uuid4(),
        task_type="generation",
        messages=(Message(role="user", content="fixture"),),
        max_tokens=10,
        prompt_template_version="fixture",
        schema_version="fixture-v1",
    )
    model = Model(
        provider="mock",
        name="first",
        config_version="1",
        is_mock=True,
        capabilities=Capabilities(streaming=True),
    )
    provider = MockLLMProviderAdapter(
        model,
        [
            "normal",
            ModelError("ERR_PROVIDER_HTTP_429", retryable=True, retry_after=2),
            "invalid",
            '{"value":7}',
            ModelError("ERR_PROVIDER_HTTP_401"),
            "part",
        ],
    )
    auth = Authorization(wp04.db)
    ledger = BudgetLedger(wp04.db)
    router = Router({"generation": (Binding(model, provider),)})
    delays = []
    gateway = ModelGateway(router, auth, ledger, pause=delays.append)

    class Output(BaseModel):
        value: int

    assert gateway.generate(tenant, req).text == "normal"
    assert gateway.structured(tenant, req, Output)[1].value == 7
    assert delays == [2] and provider.calls == 4
    with pytest.raises(ModelError, match="401"):
        gateway.generate(tenant, req)
    assert provider.calls == 5

    async def cancel():
        stream = gateway.stream_generate(tenant, req)
        assert (await anext(stream)).text == "part"
        await stream.aclose()

    asyncio.run(cancel())
    switched = model.model_copy(update={"name": "second", "config_version": "2"})
    router.replace(
        {
            "generation": (
                Binding(switched, MockLLMProviderAdapter(switched, ["changed"])),
            )
        }
    )
    assert gateway.generate(tenant, req).model == "second"
    with wp04.db.connect() as db:
        seen = db.exec_driver_sql(
            "SELECT outcome, count(*) FROM geo_core.cost_ledger GROUP BY outcome"
        ).all()
        assert dict(seen) == {
            "completed": 4,
            "ERR_PROVIDER_HTTP_429": 1,
            "ERR_PROVIDER_HTTP_401": 1,
            "ERR_STREAM_INTERRUPTED": 1,
        }
        assert (
            db.exec_driver_sql(
                "SELECT count(*) FROM geo_core.cost_ledger WHERE status='pending' AND charged_cny IS NULL"
            ).scalar_one()
            == 1
        )
    print(
        "WP07 MOCK DEMO | normal | invalid JSON repaired value=7 | 429 wait=2s injected | second model | cancelled pending"
    )
