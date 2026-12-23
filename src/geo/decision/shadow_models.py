"""Versioned contracts for isolated, read-only planning and feedback."""

from datetime import datetime
from enum import StrEnum
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


class Kind(StrEnum):
    VERIFIED_REPLAY = "VERIFIED_REPLAY"
    SIMULATED = "SIMULATED"
    NEED_FACTS = "NEED_FACTS"
    HUMAN_REVIEW = "HUMAN_REVIEW"
    TECHNICAL = "TECHNICAL"
    NO_OP = "NO_OP"
    STOP = "STOP"


class Evidence(Contract):
    key: str
    origin: Literal[
        "DOC_STATE", "VERIFIED_KB", "HUMAN_CONFIRM", "EQUIV_SCHEME", "VERIFIED_EDIT"
    ]
    reference: str
    observed_at: AwareDatetime
    expires_at: AwareDatetime | None = None
    authorized: bool

    def usable(self, as_of: datetime) -> bool:
        return (
            self.authorized
            and self.observed_at <= as_of
            and (self.expires_at is None or as_of < self.expires_at)
        )


class Budget(Contract):
    edits: int = Field(ge=0, le=10**9)
    added: int = Field(ge=0, le=10**9)
    cost: int = Field(ge=0, le=10**9)
    steps: int = Field(ge=0, le=20)


class Region(Contract):
    start: int = Field(ge=0)
    end: int = Field(gt=0)

    @model_validator(mode="after")
    def ordered(self):
        if self.start >= self.end:
            raise ValueError("Empty or reversed protected region.")
        return self


class Feature(Contract):
    name: str
    value: str | int | float | bool | None = None
    observed_at: AwareDatetime
    available: bool
    version: str

    @model_validator(mode="after")
    def availability(self):
        if self.available != (self.value is not None):
            raise ValueError("Unavailable features must carry no value.")
        return self


class Assessment(Contract):
    """Planning proxies only. Evaluation gold and future ranks use a separate export."""

    feature_values: tuple[Feature, ...] = ()
    issues: tuple[str, ...] = ()
    evidence: tuple[Evidence, ...] = ()
    quality: Literal["CLEAR", "REVIEW", "BLOCKED"] = "CLEAR"
    proxy: tuple[tuple[str, float | None], ...] = ()


class ArticleState(Contract):
    schema_version: Literal["shadow-state-v1"] = "shadow-state-v1"
    tenant_id: UUID
    project_id: UUID
    original_version: UUID
    original_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    current_version: UUID | None = None
    content: str
    query: str
    intent: str
    platform: str
    surface: str
    article_type: str
    industry: str
    policy_version: str
    model_version: str | None = None
    as_of: AwareDatetime
    protected: tuple[Region, ...] = ()
    assessment: Assessment
    remaining: Budget
    applied: tuple[str, ...] = ()
    previous_digests: tuple[str, ...] = ()
    parent: str | None = None

    @model_validator(mode="after")
    def valid_state(self):
        raw = self.content.encode()
        if self.parent is None and sha256(raw).hexdigest() != self.original_sha256:
            raise ValueError("Initial state must contain the pinned original.")
        if any(r.end > len(raw) for r in self.protected):
            raise ValueError("Protected region is outside the document.")
        for r in self.protected:
            raw[: r.start].decode()
            raw[: r.end].decode()
        if any(f.observed_at > self.as_of for f in self.assessment.feature_values):
            raise ValueError("Feature timestamp is after the planning cutoff.")
        if any(e.observed_at > self.as_of for e in self.assessment.evidence):
            raise ValueError("Evidence timestamp is after the planning cutoff.")
        return self

    @property
    def content_digest(self) -> str:
        return sha256(self.content.encode()).hexdigest()

    @property
    def fingerprint(self) -> str:
        return sha256(self.model_dump_json().encode()).hexdigest()


class Edit(Contract):
    at: int = Field(ge=0)
    before: str
    after: str


class Action(Contract):
    id: str
    strategy: str
    strategy_version: str
    operation: str | None = None
    operation_version: str | None = None
    kind: Kind
    purpose: str
    addressed_issue: str | None = None
    risks: tuple[str, ...] = ()
    requires_evidence: tuple[str, ...] = ()
    requires_actions: tuple[str, ...] = ()
    conflicts: tuple[str, ...] = ()
    prohibited_if: tuple[str, ...] = ()
    edits: tuple[Edit, ...] = ()
    expected_digest: str | None = None
    declared_cost: int = Field(ge=0, le=10**9, default=0)
    prior_gain: float = Field(ge=-10, le=10, default=0)
    recalled: bool = True
    eligible: bool = True
    reason: str | None = None

    @model_validator(mode="after")
    def validate_proposal(self):
        if (
            self.kind in (Kind.VERIFIED_REPLAY, Kind.SIMULATED)
            and self.eligible
            and (not self.edits or not self.expected_digest or not self.operation)
        ):
            raise ValueError("Executable shadow proposal requires version-bound edits.")
        return self


class Verification(Contract):
    status: Literal["PASS", "BLOCKED", "REVIEW"]
    mode: Literal["ISOLATED_WP13", "SIMULATED"]
    findings: tuple[str, ...] = ()
    wp11_approval: str | None = None
    wp12_receipt: str | None = None
    wp13_receipt: str | None = None
    candidate_version: UUID | None = None
    verified_digest: str | None = None
    verified_parent: str | None = None
    tenant_id: UUID | None = None
    project_id: UUID | None = None


class Attempt(Contract):
    state: str
    action: str
    kind: Kind
    status: str
    next_state: str | None = None
    evidence_providers: tuple[tuple[str, str, str], ...] = ()
    verification: Verification | None = None


class Feedback(Contract):
    strategy: str
    strategy_version: str
    operation: str | None
    operation_version: str | None
    eligible: bool
    recalled: bool
    selected: bool
    executed: bool
    verified: bool
    state_before: str
    state_after: str | None
    reason: str | None
    industry: str
    platform: str
    model_version: str | None
    article_type: str
    query_type: str
    valid_from: AwareDatetime
    valid_until: AwareDatetime | None = None
    experiment_result_ref: UUID | None = None
    effect_scope: Literal["SINGLE", "COMBINATION", "NONE"]
    provenance: Kind


class Result(Contract):
    algorithm: str
    policy_version: str
    seed: int = 42
    stop: str
    initial: str
    best: str
    history: tuple[ArticleState, ...]
    attempts: tuple[Attempt, ...]
    feedback: tuple[Feedback, ...]
    action_path: tuple[str, ...]
    evaluated: int
    pruned: int = 0
    research_reward: float
    solver_statuses: tuple[str, ...] = ()
    proof: Literal["EXACT_WITHIN_CONFIGURED_HORIZON", "NO_GLOBAL_OPTIMALITY_CLAIM"] = (
        "NO_GLOBAL_OPTIMALITY_CLAIM"
    )
