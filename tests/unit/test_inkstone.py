import asyncio
import json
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
from geo.infrastructure.llm.config import RoutingConfig, configured_routes
from geo.infrastructure.llm.inkstone import BASE_URL, KEY_ENV, PROVIDER, list_models
from geo.infrastructure.llm.openai_compat import OpenAICompatible


def _model():
    return Model(
        provider=PROVIDER,
        name="fixture-model",
        config_version="fixture",
        external=True,
        catalogue_id=f"{PROVIDER}:fixture-model",
        capabilities=Capabilities(streaming=True),
    )


def _request():
    return LLMRequest(
        project_id=uuid4(),
        trace_id=uuid4(),
        task_type="generation",
        messages=(Message(role="user", content="仅返回 JSON"),),
        max_tokens=16,
        prompt_template_version="fixture-1",
    )


def test_inkstone_metadata_requires_free_confirmation_and_sends_only_to_official_host(
    monkeypatch,
):
    monkeypatch.setenv(KEY_ENV, "fixture-credential")
    requests = []

    def handle(req):
        requests.append(req)
        return httpx.Response(
            200, json={"data": [{"id": "fixture-model", "not_exported": "x"}]}
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(ModelError, match="PRICE_UNCONFIRMED"):
            list_models(confirmed_no_charge=False, client=client)
        monkeypatch.setenv("GEO_INTERN_BASE_URL", "https://other.invalid/v1")
        with pytest.raises(ValueError, match="official"):
            list_models(confirmed_no_charge=True, client=client)
        assert not requests
        monkeypatch.setenv("GEO_INTERN_BASE_URL", BASE_URL)
        assert list_models(confirmed_no_charge=True, client=client) == (
            "fixture-model",
        )
    assert requests[0].method == "GET" and str(requests[0].url) == BASE_URL + "/models"
    assert not requests[0].content


def test_inkstone_routing_denies_accidental_key_reuse_and_requires_model_match(
    monkeypatch,
):
    monkeypatch.setenv(KEY_ENV, "fixture-credential")
    monkeypatch.setenv("GEO_INTERN_MODEL", "fixture-model")
    data = {
        "models": {"reviewed": {"model": _model().model_dump(), "key_env": KEY_ENV}},
        "routes": {"generation": ["reviewed"]},
    }
    assert (
        configured_routes(RoutingConfig.model_validate(data))["generation"][0].model
        == _model()
    )
    data["models"]["reviewed"]["model"]["provider"] = "other"
    data["models"]["reviewed"]["endpoint"] = "https://other.invalid"
    with pytest.raises(ValueError, match="reserved"):
        configured_routes(RoutingConfig.model_validate(data))


def test_inkstone_stream_and_provider_errors_are_mock_transport_only():
    def handle(req):
        body = json.loads(req.content)
        assert str(req.url) == BASE_URL + "/chat/completions"
        assert "thinking" not in body and "response_format" not in body
        if body.get("stream"):
            return httpx.Response(
                200,
                text=(
                    'data: {"choices":[{"delta":{"content":"可见"},"finish_reason":"stop"}]}\n\n'
                    'data: {"choices":[],"usage":{"prompt_tokens":5,"completion_tokens":2}}\n\n'
                    "data: [DONE]\n\n"
                ),
            )
        return httpx.Response(503, text="internal diagnostic must never escape")

    with httpx.Client(transport=httpx.MockTransport(handle)) as c:
        a = OpenAICompatible(_model(), BASE_URL, "fixture-credential", client=c)
        with pytest.raises(ModelError, match="^ERR_PROVIDER_HTTP_503$") as error:
            a.generate(_request(), {"type": "object"}, 1)
        assert error.value.ambiguous and not error.value.retryable

    async def stream():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as c:
            a = OpenAICompatible(
                _model(), BASE_URL, "fixture-credential", async_client=c
            )
            events = [e async for e in a.stream_generate(_request(), 1)]
            assert events[0].text == "可见"
            assert events[-1].final.usage.completion_tokens == 2

    asyncio.run(stream())


def test_inkstone_429_keeps_retry_after():
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(429, headers={"Retry-After": "3"})
        )
    ) as c:
        a = OpenAICompatible(_model(), BASE_URL, "fixture-credential", client=c)
        with pytest.raises(ModelError, match="^ERR_PROVIDER_HTTP_429$") as error:
            a.generate(_request(), None, 1)
        assert (
            error.value.retry_after == 3
            and error.value.retryable
            and not error.value.ambiguous
        )
