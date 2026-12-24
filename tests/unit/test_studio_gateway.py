from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from geo.studio.gateway import Governor, ModelError, Usage, catalogue, select


def test_route_pause_and_unsettled():
    now = datetime(2026, 12, 25, tzinfo=UTC)
    p = catalogue()[2]
    with pytest.raises(ValueError):
        select([p], "改写", now, 10, 20, "墨点")
    p = p.model_copy(
        update={
            "validation": "LOCAL_VERIFIED",
            "context": 120,
            "max_output": 64,
            "id": "sim",
        }
    )
    assert select([p], "改写", now, 10, 20, "墨点") == p
    g = Governor()
    req = SimpleNamespace(trace_id=uuid4(), model=p.id, max_tokens=20)

    def fake(*args):
        return SimpleNamespace(
            text="{}",
            trace_id=req.trace_id,
            model=p.id,
            finish_reason="length",
            usage=Usage(prompt_tokens=4, completion_tokens=20, reasoning_tokens=20),
        )

    assert g.once(req, p, now, fake, schema={"type": "object"}) is None
    assert g.paused == ["EXHAUSTED", "EMPTY_JSON"]
    with pytest.raises(ValueError):
        g.once(req, p, now, fake)
    g.review("local", "checked")
    with pytest.raises(ValueError):
        g.once(req, p, now, fake)
    g.review("local", "new request")
    req.trace_id = uuid4()

    def fail(*args):
        raise ModelError("ERR_PROVIDER_HTTP_429")

    assert g.once(req, p, now, fail) is None
    assert g.paused == ["ERR_PROVIDER_HTTP_429"] and g.ledger[-1]["actual"] is None


def test_stream_invoice_and_single_attempt_bridge():
    from decimal import Decimal

    from geo.infrastructure.llm.adapter import LLMRequest, Message
    from geo.infrastructure.llm.router import RetryPolicy

    g = Governor()
    with pytest.raises(ModelError):
        list(g.stream([{"seconds": 3, "reasoning": "thinking"}], 2))
    assert g.paused == ["NO_BODY_DEADLINE"]
    g.review("operator", "offline test")
    assert len(list(g.stream([{"seconds": 1, "text": "ok"}, {"seconds": 10}], 2))) == 2
    profile = catalogue()[2].model_copy(
        update={
            "validation": "LOCAL_VERIFIED",
            "adapter": "local",
            "context": 300,
            "max_output": 40,
            "id": "local",
        }
    )
    req = LLMRequest(
        project_id=uuid4(),
        trace_id=uuid4(),
        task_type="generation",
        messages=(Message(role="user", content="示例"),),
        max_tokens=30,
        prompt_template_version="v1",
    )
    model = SimpleNamespace(
        provider="local", config_version=profile.version, external=False, is_mock=False
    )
    gateway = SimpleNamespace(
        router=SimpleNamespace(snapshot=lambda r: [SimpleNamespace(model=model)]),
        policies={},
        generate=lambda t, r: SimpleNamespace(
            model=r.model,
            trace_id=r.trace_id,
            usage=Usage(prompt_tokens=10, completion_tokens=10),
            finish_reason="stop",
            text="ok",
        ),
    )
    args = (
        gateway,
        uuid4(),
        req,
        "改写",
        datetime(2026, 12, 25, tzinfo=UTC),
        [profile],
        10,
        "墨点",
    )
    with pytest.raises(ValueError):
        g.wp07(*args)
    gateway.policies["generation"] = RetryPolicy(network_attempts=1, total_attempts=1)
    assert g.wp07(*args).text == "ok"
    assert g.reconcile(req.trace_id, "墨点", "0.07", "fixture") == Decimal(".02")
    with pytest.raises(ValueError):
        g.reconcile(req.trace_id, "墨点", "0.07", "fixture")
