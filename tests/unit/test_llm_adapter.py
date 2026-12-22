import asyncio
from uuid import uuid4

import httpx
import pytest

from geo.infrastructure.llm.adapter import (
    Capabilities,
    LLMRequest,
    Message,
    Model,
    ModelError,
)
from geo.infrastructure.llm.openai_compat import OpenAICompatible
from geo.infrastructure.llm.router import Binding, Circuit, ModelGateway, Router


def request() -> LLMRequest:
    return LLMRequest(
        project_id=uuid4(),
        trace_id=uuid4(),
        task_type="generation",
        messages=(Message(role="user", content="fixture"),),
        max_tokens=10,
        prompt_template_version="fixture-v1",
        schema_version="1",
    )


def test_openai_wire_usage_and_model_alias():
    def handle(_):
        return httpx.Response(
            200,
            json={
                "model": "alias",
                "id": "fixture-id",
                "choices": [
                    {
                        "message": {
                            "content": "<think>hidden</think>visible",
                            "reasoning_content": "private",
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 12,
                    "completion_tokens": 3,
                    "prompt_cache_hit_tokens": 2,
                    "total_tokens": 15,
                },
            },
        )

    model = Model(provider="fixture", name="alias", config_version="1", external=True)
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        result = OpenAICompatible(
            model, "https://example.invalid", "fixture", client=client
        ).generate(request(), None, 1)
    assert (
        result.text,
        result.model_snapshot_id,
        result.usage.cached_tokens,
        result.provider_request_id,
    ) == ("visible", None, 2, "fixture-id")
    assert result.usage.source == "provider"


def test_circuit_open_half_open_and_recovery():
    now = [0.0]
    circuit = Circuit(failures=2, cooldown=5, clock=lambda: now[0])
    for _ in range(2):
        circuit.enter()
        circuit.leave(True)
    with pytest.raises(ModelError, match="CIRCUIT"):
        circuit.enter()
    now[0] = 5
    circuit.enter()
    with pytest.raises(ModelError, match="CIRCUIT"):
        circuit.enter()
    circuit.leave(False)
    circuit.enter()
    circuit.leave(False)


def test_stream_terminal_usage_and_interruption():
    req = request()

    async def run(terminal):
        chunks = (
            'data: {"model":"alias","choices":[{"delta":{"content":"ok"},"finish_reason":null}]}\n\n'
            'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
            'data: {"choices":[],"usage":{"prompt_tokens":12,"completion_tokens":3,"total_tokens":15}}\n\n'
        )
        if terminal:
            chunks += "data: [DONE]\n\n"
        handler = lambda _: httpx.Response(200, text=chunks)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            model = Model(
                provider="fixture",
                name="alias",
                config_version="1",
                capabilities=Capabilities(streaming=True),
            )
            provider = OpenAICompatible(
                model, "https://example.invalid", "fixture", async_client=client
            )
            return [event async for event in provider.stream_generate(req, 1)]

    assert asyncio.run(run(True))[-1].final.usage.total_tokens == 15
    with pytest.raises(ModelError, match="INTERRUPTED"):
        asyncio.run(run(False))


def test_unapproved_provider_has_zero_transport_calls():
    class Deny:
        def check(self, *args):
            raise ModelError("ERR_TENANT_FORBIDDEN")

    calls = []

    def handle(req):
        calls.append(req)
        return httpx.Response(401)

    model = Model(
        provider="fixture",
        name="alias",
        config_version="1",
        external=True,
        catalogue_id="fixture",
    )
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        provider = OpenAICompatible(
            model, "https://example.invalid", "fixture", client=client
        )
        gateway = ModelGateway(
            Router({"generation": (Binding(model, provider),)}), Deny(), None
        )
        with pytest.raises(ModelError, match="FORBIDDEN"):
            gateway.generate(uuid4(), request())
    assert not calls


def test_deepseek_json_object_and_explicit_thinking_use_mock_transport():
    import json

    captured = []

    def handle(req):
        captured.append(json.loads(req.content))
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]},
        )

    model = Model(
        provider="deepseek",
        name="fixture-alias",
        config_version="fixture",
        capabilities=Capabilities(json_mode="object"),
    )
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        OpenAICompatible(
            model,
            "https://api.deepseek.com",
            "fixture",
            thinking="disabled",
            client=client,
        ).generate(request(), {"type": "object"}, 1)
        with pytest.raises(ValueError, match="official DeepSeek"):
            OpenAICompatible(
                model, "https://example.invalid", "fixture", thinking="disabled"
            )
    assert captured[0]["response_format"] == {"type": "json_object"}
    assert captured[0]["thinking"] == {"type": "disabled"}
