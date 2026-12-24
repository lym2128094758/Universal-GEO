"""Chat Completions HTTP boundary. Vendor payloads stay in this module."""

import asyncio
import json
import re
from collections.abc import AsyncIterator
from time import monotonic
from typing import Literal
from uuid import UUID

import httpx

from geo.infrastructure.llm.adapter import (
    LLMRequest,
    LLMResponse,
    Model,
    ModelError,
    StreamEvent,
    Usage,
)
from geo.infrastructure.llm.inkstone import PROVIDER, official_endpoint


def _check(response: httpx.Response) -> None:
    status = response.status_code
    if status < 300:
        return
    retryable = status == 429 or status in {500, 502, 503, 504}
    try:
        delay = min(300.0, max(0.0, float(response.headers.get("Retry-After", "0"))))
    except ValueError:
        delay = 0.0
    raise ModelError(
        f"ERR_PROVIDER_HTTP_{status}",
        retryable=retryable,
        retry_after=delay,
        ambiguous=status >= 500,
    )


def _usage(data: dict) -> Usage:
    tokens = data.get("usage")
    if not isinstance(tokens, dict):
        return Usage()
    details = tokens.get("prompt_tokens_details") or {}
    completion = tokens.get("completion_tokens_details") or {}
    return Usage(
        prompt_tokens=tokens.get("prompt_tokens"),
        completion_tokens=tokens.get("completion_tokens"),
        total_tokens=tokens.get("total_tokens"),
        cached_tokens=tokens.get(
            "prompt_cache_hit_tokens", details.get("cached_tokens")
        ),
        reasoning_tokens=completion.get(
            "reasoning_tokens", tokens.get("reasoning_tokens")
        ),
        source="provider",
    )


def _visible(text: str) -> str:
    return re.sub(
        r"<think>.*?(?:</think>|$)", "", text, flags=re.DOTALL | re.IGNORECASE
    )


class _VisibleStream:
    def __init__(self) -> None:
        self.pending = ""
        self.hidden = False

    def feed(self, content: str) -> str:
        self.pending += content
        output = []
        while self.pending:
            tag = "</think>" if self.hidden else "<think>"
            position = self.pending.lower().find(tag)
            if position >= 0:
                if not self.hidden:
                    output.append(self.pending[:position])
                self.pending = self.pending[position + len(tag) :]
                self.hidden = not self.hidden
                continue
            tail = next(
                (
                    size
                    for size in range(min(len(tag) - 1, len(self.pending)), 0, -1)
                    if self.pending[-size:].lower() == tag[:size]
                ),
                0,
            )
            if not self.hidden:
                output.append(self.pending[:-tail] if tail else self.pending)
            self.pending = self.pending[-tail:] if tail else ""
            break
        return "".join(output)


class OpenAICompatible:
    def __init__(
        self,
        model: Model,
        base_url: str,
        api_key: str,
        *,
        thinking: Literal["enabled", "disabled"] | None = None,
        client: httpx.Client | None = None,
        async_client: httpx.AsyncClient | None = None,
        require_reported_model: bool = False,
    ) -> None:
        if model.provider == PROVIDER:
            base_url = official_endpoint(base_url)
        url = httpx.URL(base_url)
        if (
            url.scheme != "https"
            or not url.host
            or url.userinfo
            or url.query
            or url.fragment
            or not api_key
        ):
            raise ValueError("Configure a trusted HTTPS endpoint and credential.")
        if thinking is not None and (
            model.provider != "deepseek" or url.host != "api.deepseek.com"
        ):
            raise ValueError(
                "The thinking option requires the official DeepSeek provider."
            )
        self.thinking = thinking
        self.model = model
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.headers = {"Authorization": f"Bearer {api_key}"}
        self.client = client
        self.async_client = async_client
        self.require_reported_model = require_reported_model

    def _body(self, request: LLMRequest, schema: dict | None) -> dict:
        body = {
            "model": self.model.name,
            "messages": [m.model_dump() for m in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        if self.thinking is not None:
            body["thinking"] = {"type": self.thinking}
            if self.thinking == "enabled":
                body.pop("temperature", None)
        if schema and self.model.capabilities.json_mode == "schema":
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "geo_output",
                    "strict": True,
                    "schema": schema,
                },
            }
        elif schema and self.model.capabilities.json_mode == "object":
            body["response_format"] = {"type": "json_object"}
        return body

    def _result(
        self,
        request: LLMRequest,
        data: dict,
        content: str,
        finish: str,
        provider_id: str | None,
        start: float,
    ) -> LLMResponse:
        if self.require_reported_model and data.get("model") != self.model.name:
            raise ModelError("ERR_PROVIDER_MODEL_UNCONFIRMED", ambiguous=True)
        visible = _visible(content)
        if self.model.provider == PROVIDER:
            credential = self.headers["Authorization"].removeprefix("Bearer ")
            identifier = provider_id or data.get("id") or ""
            if (
                credential == visible
                or credential == identifier
                or len(credential) >= 12
                and (credential in visible or credential in identifier)
            ):
                raise ModelError("ERR_PROVIDER_SENSITIVE_RESPONSE", ambiguous=True)
        return LLMResponse(
            text=visible,
            provider=self.model.provider,
            requested_model=self.model.name,
            model=data.get("model") or self.model.name,
            model_snapshot_id=data.get("model_snapshot_id")
            if self.model.capabilities.snapshot == "explicit"
            else None,
            provider_request_id=provider_id or data.get("id"),
            model_config_version=self.model.config_version,
            prompt_template_version=request.prompt_template_version,
            schema_version=request.schema_version,
            usage=_usage(data),
            finish_reason=finish,
            latency_ms=int((monotonic() - start) * 1000),
            trace_id=UUID(str(request.trace_id)),
        )

    def generate(
        self, request: LLMRequest, schema: dict | None, timeout: float
    ) -> LLMResponse:
        start = monotonic()
        try:
            if self.client is None:
                response = asyncio.run(self._post(request, schema, timeout))
            else:
                response = self.client.post(
                    self.url,
                    headers=self.headers,
                    json=self._body(request, schema),
                    timeout=timeout,
                    follow_redirects=False,
                )
            self._check_response(response)
            data = response.json()
            choice = data["choices"][0]
            return self._result(
                request,
                data,
                choice["message"].get("content") or "",
                choice["finish_reason"],
                response.headers.get("x-request-id"),
                start,
            )
        except httpx.ConnectTimeout:
            raise ModelError("ERR_PROVIDER_TIMEOUT", retryable=True) from None
        except TimeoutError:
            raise ModelError("ERR_PROVIDER_TIMEOUT", ambiguous=True) from None
        except httpx.TransportError:
            raise ModelError("ERR_PROVIDER_TRANSPORT", ambiguous=True) from None
        except (AttributeError, KeyError, IndexError, TypeError, ValueError):
            raise ModelError("ERR_PROVIDER_RESPONSE", ambiguous=True) from None

    def _check_response(self, response: httpx.Response) -> None:
        try:
            _check(response)
        except ModelError as exc:
            if self.model.provider == PROVIDER and exc.ambiguous:
                # The endpoint has no confirmed request-idempotency guarantee.
                raise ModelError(exc.code, ambiguous=True) from None
            raise

    async def _post(
        self, request: LLMRequest, schema: dict | None, timeout: float
    ) -> httpx.Response:
        async with (
            asyncio.timeout(timeout),
            httpx.AsyncClient(follow_redirects=False, trust_env=False) as client,
        ):
            return await client.post(
                self.url,
                headers=self.headers,
                json=self._body(request, schema),
                timeout=timeout,
            )

    async def stream_generate(
        self, request: LLMRequest, timeout: float
    ) -> AsyncIterator[StreamEvent]:
        visible = _VisibleStream()
        start = monotonic()
        own = self.async_client is None
        client = self.async_client or httpx.AsyncClient(
            follow_redirects=False, trust_env=False
        )
        body = self._body(request, None) | {
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        text_parts = []
        info: dict = {}
        finish = None
        done = False
        try:
            async with client.stream(
                "POST",
                self.url,
                headers=self.headers,
                json=body,
                timeout=timeout,
                follow_redirects=False,
            ) as response:
                self._check_response(response)
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        done = True
                        break
                    event = json.loads(payload)
                    info.update(
                        {
                            key: event[key]
                            for key in ("model", "id", "model_snapshot_id", "usage")
                            if event.get(key) is not None
                        }
                    )
                    for choice in event.get("choices", []):
                        delta = visible.feed(
                            choice.get("delta", {}).get("content") or ""
                        )
                        if delta:
                            text_parts.append(delta)
                            yield StreamEvent(text=delta)
                        finish = choice.get("finish_reason") or finish
                if not done or finish is None:
                    raise ModelError("ERR_STREAM_INTERRUPTED", ambiguous=True)
                final = self._result(
                    request,
                    info,
                    "".join(text_parts),
                    finish,
                    response.headers.get("x-request-id"),
                    start,
                )
                yield StreamEvent(final=final)
        except (httpx.TransportError, AttributeError, KeyError, TypeError, ValueError):
            raise ModelError("ERR_STREAM_INTERRUPTED", ambiguous=True) from None
        finally:
            if own:
                await client.aclose()
