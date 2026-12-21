"""Offline scripted provider. Every scripted response is marked mock."""

from collections import deque
from collections.abc import AsyncIterator
from threading import Lock

from geo.infrastructure.llm.adapter import (
    LLMRequest,
    LLMResponse,
    Model,
    ModelError,
    StreamEvent,
    Usage,
)


class MockLLMProviderAdapter:
    def __init__(
        self,
        model: Model,
        responses: list[str | ModelError],
        usage: Usage | None = None,
        *,
        interrupt: bool = False,
    ) -> None:
        self.model = model
        self.responses = deque(responses)
        self.usage = (
            usage
            or Usage(
                prompt_tokens=10, completion_tokens=2, cached_tokens=0, total_tokens=12
            )
        ).model_copy(update={"source": "mock"})
        self.calls = 0
        self.interrupt = interrupt
        self.lock = Lock()

    def generate(
        self, request: LLMRequest, schema: dict | None, timeout: float
    ) -> LLMResponse:
        with self.lock:
            self.calls += 1
            item = self.responses.popleft() if self.responses else "fixture response"
        if isinstance(item, ModelError):
            raise item
        return LLMResponse(
            text=item,
            provider=self.model.provider,
            requested_model=self.model.name,
            model=self.model.name,
            model_snapshot_id=f"mock:{self.model.config_version}",
            model_config_version=self.model.config_version,
            prompt_template_version=request.prompt_template_version,
            schema_version=request.schema_version,
            finish_reason="stop",
            latency_ms=0,
            usage=self.usage,
            trace_id=request.trace_id,
            is_mock=True,
        )

    async def stream_generate(
        self, request: LLMRequest, timeout: float
    ) -> AsyncIterator[StreamEvent]:
        response = self.generate(request, None, timeout)
        yield StreamEvent(text=response.text)
        if self.interrupt:
            raise ModelError("ERR_STREAM_INTERRUPTED", ambiguous=True)
        yield StreamEvent(final=response)
