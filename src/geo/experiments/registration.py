"""Frozen preregistration and provenance for one experiment execution profile."""

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from geo.experiments.assignment import Mode
from geo.experiments.design import Strict, Text
from geo.experiments.provenance import digest


class RunState(StrEnum):
    DRAFT = "DRAFT"
    REGISTERED = "REGISTERED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    INVALIDATED = "INVALIDATED"
    TERMINATED = "TERMINATED"
    ARCHIVED = "ARCHIVED"


TRANSITIONS = {
    RunState.DRAFT: {RunState.REGISTERED},
    RunState.REGISTERED: {RunState.PENDING_APPROVAL},
    RunState.PENDING_APPROVAL: {RunState.APPROVED, RunState.TERMINATED},
    RunState.APPROVED: {RunState.RUNNING, RunState.TERMINATED},
    RunState.RUNNING: {
        RunState.PAUSED,
        RunState.COMPLETED,
        RunState.TERMINATED,
        RunState.INVALIDATED,
    },
    RunState.PAUSED: {RunState.RUNNING, RunState.TERMINATED, RunState.INVALIDATED},
    RunState.COMPLETED: {RunState.ARCHIVED, RunState.INVALIDATED},
    RunState.TERMINATED: {RunState.ARCHIVED},
    RunState.INVALIDATED: {RunState.ARCHIVED},
}


class Protocol(Strict):
    experiment_id: UUID
    revision: int = Field(gt=0)
    creator: Text
    hypothesis: Text
    strategy_versions: dict[str, str]
    executor_version: Text
    environment: Literal["E0", "E1", "E2", "E3"]
    source: Literal["SIMULATED", "OFFLINE_LOCAL"]
    allocation: Mode
    families: dict[UUID, str]
    versions: dict[UUID, dict[str, UUID]]
    arms: tuple[Text, ...] = Field(min_length=1)
    query_versions: dict[str, str]
    query_pool_version: Text
    platform: Text
    surface_type: Literal["local_offline", "api_fixed_context"]
    model_version: Text
    real_model: bool = False
    window_start: AwareDatetime
    window_end: AwareDatetime
    primary: tuple[Text, ...] = Field(min_length=1)
    secondary: tuple[Text, ...] = ()
    safeguards: tuple[Text, ...] = Field(min_length=1)
    repeats: int = Field(gt=0)
    minimum_families: int = Field(gt=0)
    budget_cny: Literal[0] = 0
    query_families: dict[str, UUID] = Field(default_factory=dict)
    manifest_artifact_hash: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    stopping_rule: Text
    seed: int

    @model_validator(mode="after")
    def validate_manifest(self) -> "Protocol":
        if (
            self.families.keys() != self.versions.keys()
            or len(self.families) < self.minimum_families
            or any(
                set(versions) != set(self.arms) for versions in self.versions.values()
            )
            or len(set(self.arms)) != len(self.arms)
            or not self.query_versions
            or (
                self.query_families
                and (
                    self.query_families.keys() != self.query_versions.keys()
                    or not set(self.query_families.values()) <= self.families.keys()
                )
            )
            or self.window_start >= self.window_end
            or (self.environment == "E2" and self.source != "SIMULATED")
            or (self.environment == "E3" and self.repeats != 1)
            or (
                self.real_model
                and (self.source != "OFFLINE_LOCAL" or self.environment != "E3")
            )
        ):
            raise ValueError("Incomplete or incompatible preregistration profile.")
        return self

    @property
    def preregistration_hash(self) -> str:
        return digest(self.model_dump(mode="json"))


class Observation(Strict):
    assignment_id: UUID
    article_version_id: UUID
    query_id: Text
    repeat_index: int = Field(ge=0)
    state: Literal[
        "OBSERVED", "NO_CITATION", "NO_ANSWER", "NOT_INDEXED", "FAILED", "UNKNOWN"
    ]
    metrics: dict[str, float] = Field(default_factory=dict)
    artifact_hash: str = Field(pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def validate_outcome(self) -> "Observation":
        if self.state not in {"OBSERVED", "NO_CITATION"} and self.metrics:
            raise ValueError("Missing observations cannot carry outcome metrics.")
        return self
