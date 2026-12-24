"""Vendor-neutral model contracts."""

from collections.abc import AsyncIterator
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Task = Literal[
    "diagnosis",
    "extraction",
    "generation",
    "verification",
    "embedding",
    "reranking",
    "document_parsing",
]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class Message(Contract):
    role: Literal["system", "user", "assistant"]
    content: str


class LLMRequest(Contract):
    project_id: UUID
    trace_id: UUID
    task_type: Task
    messages: tuple[Message, ...] = Field(min_length=1)
    temperature: float = Field(default=0, ge=0, le=2)
    max_tokens: int = Field(gt=0)
    model: str | None = None
    prompt_template_version: str
    schema_version: str | None = None
    exact_snapshot_required: bool = False
    material_ids: tuple[UUID, ...] = ()
    generation_run_id: UUID | None = None


class Usage(Contract):
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    cached_tokens: int | None = Field(default=None, ge=0)
    reasoning_tokens: int | None = Field(
        default=None, ge=0, exclude_if=lambda count: count is None
    )
    total_tokens: int | None = Field(default=None, ge=0)
    source: Literal["provider", "tokenizer", "estimate", "unknown", "mock"] = "unknown"

    @model_validator(mode="after")
    def validate_counts(self) -> "Usage":
        if self.reasoning_tokens is not None and (
            self.completion_tokens is None
            or self.reasoning_tokens > self.completion_tokens
        ):
            raise ValueError("Invalid reasoning token count.")
        if self.cached_tokens is not None and (
            self.prompt_tokens is None or self.cached_tokens > self.prompt_tokens
        ):
            raise ValueError("Invalid cached token count.")
        return self


class LLMResponse(Contract):
    text: str
    provider: str
    requested_model: str
    model: str
    model_snapshot_id: str | None = None
    provider_request_id: str | None = None
    model_config_version: str
    prompt_template_version: str
    schema_version: str | None = None
    usage: Usage
    finish_reason: str
    latency_ms: int = Field(ge=0)
    trace_id: UUID
    is_mock: bool = False
    ledger_call_id: UUID | None = None


class StreamEvent(Contract):
    text: str = ""
    final: LLMResponse | None = None


class Capabilities(Contract):
    json_mode: Literal["schema", "object", "prompt"] = "prompt"
    streaming: bool = False
    embedding: bool = False
    reranker: bool = False
    multimodal: bool = False
    system_message: bool = True
    max_context: int = Field(default=8192, gt=0)
    max_output: int = Field(default=2048, gt=0)
    rpm: int = Field(default=60, ge=1)
    tpm: int = Field(default=120000, ge=1)
    concurrency: int = Field(default=4, ge=1)
    snapshot: Literal["explicit", "alias_only"] = "alias_only"


class Model(Contract):
    provider: str
    name: str
    config_version: str
    catalogue_id: str | None = None
    external: bool = False
    is_mock: bool = False
    capabilities: Capabilities = Capabilities()


class ModelError(Exception):
    def __init__(
        self,
        code: str,
        *,
        retryable: bool = False,
        retry_after: float = 0,
        ambiguous: bool = False,
    ) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable
        self.retry_after = retry_after
        self.ambiguous = ambiguous


class LLMProviderAdapter(Protocol):
    def generate(
        self, request: LLMRequest, schema: dict | None, timeout: float
    ) -> LLMResponse: ...
    def stream_generate(
        self, request: LLMRequest, timeout: float
    ) -> AsyncIterator[StreamEvent]: ...
