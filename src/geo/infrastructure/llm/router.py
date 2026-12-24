"""Immutable per-call routing snapshots, retries, and process-local circuit state."""

import asyncio
import json
from collections import deque
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import aclosing
from dataclasses import dataclass
from random import uniform
from threading import Lock
from time import monotonic, sleep
from uuid import UUID

from pydantic import BaseModel, ValidationError

from geo.infrastructure.llm.adapter import (
    LLMProviderAdapter,
    LLMRequest,
    LLMResponse,
    Message,
    Model,
    ModelError,
    StreamEvent,
    Task,
)
from geo.infrastructure.llm.attempt_journal import AttemptJournal
from geo.infrastructure.llm.authorization import Authorization
from geo.infrastructure.llm.budget import BudgetLedger
from geo.infrastructure.llm.inkstone import PROVIDER


@dataclass(frozen=True)
class Binding:
    model: Model
    adapter: LLMProviderAdapter


@dataclass(frozen=True)
class RetryPolicy:
    timeout: float = 30
    total_timeout: float = 90
    network_attempts: int = 3
    total_attempts: int = 5

    def __post_init__(self) -> None:
        if not (
            0 < self.timeout <= self.total_timeout
            and 1 <= self.network_attempts <= self.total_attempts <= 10
        ):
            raise ValueError("Invalid task retry policy.")


class Router:
    def __init__(self, routes: Mapping[Task, tuple[Binding, ...]]) -> None:
        self.lock = Lock()
        self.replace(routes)

    def replace(self, routes: Mapping[Task, tuple[Binding, ...]]) -> None:
        valid = {
            "diagnosis",
            "extraction",
            "generation",
            "verification",
            "embedding",
            "reranking",
            "document_parsing",
        }
        snapshot = {task: tuple(bindings) for task, bindings in routes.items()}
        if not snapshot or any(
            task not in valid or not bindings for task, bindings in snapshot.items()
        ):
            raise ValueError("Incomplete model routes.")
        for bindings in snapshot.values():
            if len({b.model.name for b in bindings}) != len(bindings):
                raise ValueError("Duplicate model names in a task route.")
            for binding in bindings:
                if binding.model != getattr(binding.adapter, "model", binding.model):
                    raise ValueError("Model metadata must match adapter configuration.")
                if binding.model.external and binding.model.is_mock:
                    raise ValueError("A mock model cannot dispatch externally.")
        with self.lock:
            self.routes = snapshot

    def snapshot(self, request: LLMRequest) -> tuple[Binding, ...]:
        with self.lock:
            options = self.routes.get(request.task_type, ())
        if request.model is not None:
            options = tuple(b for b in options if b.model.name == request.model)
        if not options:
            raise ModelError("ERR_MODEL_CAPABILITY_UNAVAILABLE")
        return options


class Circuit:
    def __init__(
        self,
        failures: int = 3,
        cooldown: float = 30,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self.threshold, self.cooldown, self.clock = failures, cooldown, clock
        self.failures = 0
        self.until = 0.0
        self.probing = False
        self.lock = Lock()

    def enter(self) -> None:
        with self.lock:
            if self.probing or self.clock() < self.until:
                raise ModelError("ERR_PROVIDER_CIRCUIT_OPEN", retryable=True)
            self.probing = self.until != 0

    def leave(self, failure: bool) -> None:
        with self.lock:
            self.failures = self.failures + 1 if failure else 0
            if failure and (self.probing or self.failures >= self.threshold):
                self.until = self.clock() + self.cooldown
            elif not failure:
                self.until = 0.0
            self.probing = False


class DispatchLimits:
    def __init__(self) -> None:
        self.events: deque[tuple[float, int]] = deque()
        self.active = 0
        self.lock = Lock()

    def enter(self, model: Model, tokens: int) -> None:
        caps = model.capabilities
        now = monotonic()
        with self.lock:
            while self.events and self.events[0][0] <= now - 60:
                self.events.popleft()
            if (
                self.active >= caps.concurrency
                or len(self.events) >= caps.rpm
                or sum(n for _, n in self.events) + tokens > caps.tpm
            ):
                raise ModelError(
                    "ERR_MODEL_RATE_LIMIT",
                    retry_after=max(0.0, 60 - (now - self.events[0][0]))
                    if self.events
                    else 0,
                )
            self.events.append((now, tokens))
            self.active += 1

    def leave(self) -> None:
        with self.lock:
            self.active -= 1


def _unique_object(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("Duplicate JSON property.")
    return value


class ModelGateway:
    def __init__(
        self,
        router: Router,
        auth: Authorization,
        ledger: BudgetLedger,
        *,
        policies: Mapping[Task, RetryPolicy] | None = None,
        pause: Callable[[float], None] = sleep,
        observe_attempt: Callable[[LLMRequest, LLMResponse], None] | None = None,
        attempt_journal: AttemptJournal | None = None,
    ) -> None:
        self.observe_attempt = observe_attempt
        self.attempt_journal = attempt_journal
        self.router, self.auth, self.ledger = router, auth, ledger
        self.policies = dict(policies or {})
        self.pause = pause
        self.circuits: dict[str, Circuit] = {}
        self.limits: dict[tuple[str, str], DispatchLimits] = {}
        self.lock = Lock()

    def _controls(self, model: Model) -> tuple[Circuit, DispatchLimits]:
        with self.lock:
            return (
                self.circuits.setdefault(model.provider, Circuit()),
                self.limits.setdefault((model.provider, model.name), DispatchLimits()),
            )

    @staticmethod
    def _tokens(request: LLMRequest, model: Model, *, stream: bool = False) -> int:
        caps = model.capabilities
        # UTF-8 upper bound plus protocol framing for supported byte-level tokenizers.
        size = (
            sum(len(m.content.encode()) + 24 for m in request.messages) * 2
            + request.max_tokens
            + 32
        )
        if (
            request.max_tokens > caps.max_output
            or size > caps.max_context
            or (stream and not caps.streaming)
            or (
                request.exact_snapshot_required
                and caps.snapshot != "explicit"
                and not model.is_mock
            )
            or (
                not caps.system_message
                and any(m.role == "system" for m in request.messages)
            )
        ):
            raise ModelError("ERR_MODEL_CAPABILITY_UNAVAILABLE")
        return size

    def generate(self, tenant: UUID, request: LLMRequest) -> LLMResponse:
        return self._run(tenant, request, None)[0]

    def structured(
        self, tenant: UUID, request: LLMRequest, schema: type[BaseModel]
    ) -> tuple[LLMResponse, BaseModel]:
        if not request.schema_version:
            raise ModelError("ERR_SCHEMA_INVALID")
        result, parsed = self._run(tenant, request, schema)
        assert parsed is not None
        return result, parsed

    def _run(
        self, tenant: UUID, request: LLMRequest, schema: type[BaseModel] | None
    ) -> tuple[LLMResponse, BaseModel | None]:
        choices = self.router.snapshot(request)
        policy = self.policies.get(request.task_type, RetryPolicy())
        deadline = monotonic() + policy.total_timeout
        schema_json = schema.model_json_schema() if schema else None
        last = ModelError("ERR_MODEL_CAPABILITY_UNAVAILABLE")
        repairs = consecutive_failures = index = 0
        for attempt in range(policy.total_attempts):
            binding = choices[index]
            model = binding.model
            # A request starting local is never escalated to an external fallback.
            if not choices[0].model.external and model.external:
                break
            extra = ()
            if schema_json and model.capabilities.json_mode != "schema":
                extra = (
                    Message(
                        role="user",
                        content="Return only a JSON object matching: "
                        + json.dumps(schema_json),
                    ),
                )
            if repairs:
                extra += (
                    Message(
                        role="user",
                        content="Repair the output format. Return valid JSON matching the schema.",
                    ),
                )
            wire = request.model_copy(update={"messages": request.messages + extra})
            if monotonic() >= deadline:
                raise ModelError("ERR_PROVIDER_DEADLINE")
            token_bound = self._tokens(wire, model)
            self.auth.check(tenant, request, model, schema_json)
            circuit, limiter = self._controls(model)
            try:
                circuit.enter()
            except ModelError as exc:
                last = exc
                if index + 1 == len(choices):
                    raise
                index += 1
                continue
            failed = False
            response = None
            try:
                try:
                    limiter.enter(model, token_bound)
                except ModelError as exc:
                    if (
                        not self.attempt_journal
                        or not exc.retry_after
                        or monotonic() + exc.retry_after >= deadline
                    ):
                        raise
                    self.pause(exc.retry_after)
                    limiter.enter(model, token_bound)
                try:
                    response = self._dispatch(
                        tenant,
                        request,
                        wire,
                        schema_json,
                        binding,
                        policy,
                        deadline,
                        attempt,
                    )
                finally:
                    limiter.leave()
            except ModelError as exc:
                failed = exc.retryable or exc.ambiguous
                last = exc
                if not exc.retryable:
                    raise
                consecutive_failures += 1
                if consecutive_failures >= policy.network_attempts:
                    if index + 1 == len(choices):
                        raise
                    index += 1
                    consecutive_failures = 0
                delay = max(
                    exc.retry_after,
                    0.1 * 2 ** min(consecutive_failures, 5) + uniform(0, 0.05),
                )
                if monotonic() + delay >= deadline:
                    raise ModelError("ERR_PROVIDER_DEADLINE") from None
                self.pause(delay)
            finally:
                circuit.leave(failed)
            if response is None:
                continue
            if model.external:
                self.auth.check(tenant, request, model, schema_json)
            if self.observe_attempt is not None:
                self.observe_attempt(wire, response)
            if monotonic() > deadline:
                raise ModelError("ERR_PROVIDER_DEADLINE")
            if model.provider == PROVIDER:
                if response.finish_reason != "stop":
                    raise ModelError(
                        "ERR_MODEL_OUTPUT_TRUNCATED"
                        if response.finish_reason == "length"
                        else "ERR_MODEL_FINISH_REASON"
                    )
                if not response.text.strip():
                    last = ModelError("ERR_MODEL_EMPTY_OUTPUT")
                    if schema is None:
                        raise last
                    repairs += 1
                    continue
            if request.exact_snapshot_required and not response.model_snapshot_id:
                raise ModelError("ERR_MODEL_SNAPSHOT_UNKNOWN")
            if schema is None:
                return response, None
            try:
                if model.provider == PROVIDER:
                    json.loads(response.text, object_pairs_hook=_unique_object)
                else:
                    json.loads(response.text)
            except ValueError:
                last = ModelError("ERR_MODEL_JSON_SYNTAX")
            else:
                try:
                    return response, schema.model_validate_json(
                        response.text, strict=True, extra="forbid"
                    )
                except ValidationError:
                    last = ModelError("ERR_MODEL_JSON_SCHEMA")
            if repairs == 2:
                raise last
            repairs += 1
        raise last

    def _dispatch(
        self, tenant, request, wire, schema, binding, policy, deadline, attempt
    ):
        model = binding.model
        journal = self.attempt_journal if model.external else None
        key = journal.key(wire, model, schema, attempt) if journal else None
        cached = journal.lookup(key) if journal else None
        if isinstance(cached, ModelError):
            raise cached
        if cached is not None:
            return cached
        reservation = self.ledger.reserve(tenant, request, model)
        begun = False
        try:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise ModelError("ERR_PROVIDER_DEADLINE")
            self.auth.check(tenant, request, model, schema)
            if journal:
                journal.begin(key, reservation.call_id)
                begun = True
            response = binding.adapter.generate(
                wire, schema, min(policy.timeout, remaining)
            )
        except ModelError as exc:
            self.ledger.settle(
                tenant, reservation, None, exc.code, ambiguous=exc.ambiguous
            )
            if begun:
                journal.failed(key, exc)
            raise
        except Exception:  # noqa: BLE001 - a failed transport may already have billed.
            code = ModelError("ERR_PROVIDER_RESPONSE", ambiguous=True)
            self.ledger.settle(
                tenant, reservation, None, code.code, ambiguous=begun or journal is None
            )
            if begun:
                journal.failed(key, code)
            raise code from None
        self.ledger.settle(tenant, reservation, response, "completed")
        if model.external:
            response = response.model_copy(
                update={"ledger_call_id": reservation.call_id}
            )
        if begun:
            journal.complete(key, response)
        return response

    async def stream_generate(
        self, tenant: UUID, request: LLMRequest
    ) -> AsyncIterator[StreamEvent]:
        binding = self.router.snapshot(request)[0]
        model = binding.model
        policy = self.policies.get(request.task_type, RetryPolicy())
        bound = self._tokens(request, model, stream=True)
        self.auth.check(tenant, request, model, None)
        circuit, limiter = self._controls(model)
        circuit.enter()
        active = failed = False
        reservation = None
        response = None
        outcome = "ERR_STREAM_INTERRUPTED"
        try:
            limiter.enter(model, bound)
            active = True
            reservation = self.ledger.reserve(tenant, request, model)
            self.auth.check(tenant, request, model, None)
            async with asyncio.timeout(policy.total_timeout):
                async with aclosing(
                    binding.adapter.stream_generate(request, policy.timeout)
                ) as stream:
                    async for event in stream:
                        if event.final is not None:
                            response = event.final
                            if (
                                request.exact_snapshot_required
                                and not response.model_snapshot_id
                            ):
                                raise ModelError("ERR_MODEL_SNAPSHOT_UNKNOWN")
                            self.ledger.settle(
                                tenant, reservation, response, "completed"
                            )
                            yield event
                            return
                        yield event
            raise ModelError(outcome, ambiguous=True)
        except TimeoutError:
            failed = True
            outcome = "ERR_PROVIDER_TIMEOUT"
            raise ModelError(outcome, ambiguous=True) from None
        except ModelError as exc:
            failed = exc.retryable or exc.ambiguous
            outcome = exc.code
            raise
        finally:
            if reservation is not None:
                self.ledger.settle(
                    tenant,
                    reservation,
                    response,
                    outcome,
                    ambiguous=outcome != "ERR_TENANT_FORBIDDEN",
                )
            if active:
                limiter.leave()
            circuit.leave(failed)
