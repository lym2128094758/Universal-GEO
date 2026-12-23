"""Typed experiment boundary and forward-only evidence proposals."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from geo.experiments.design import Strict, Text

Environment = Literal["E0", "E1", "E2", "E3", "E4", "E5", "E6"]


class DeferredCollection(Strict):
    """Reserved connector input, deliberately unable to execute."""

    environment: Literal["E4", "E5", "E6"]
    experiment_id: UUID
    tenant_id: UUID
    project_id: UUID
    authorization_reference: Text
    platform: Text
    surface_type: Text
    preregistration_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    budget_cny: Literal[0] = 0

    def report(self) -> dict:
        return {
            "state": "NOT_RUN",
            "environment": self.environment,
            "reason": "CONNECTOR_NOT_ENABLED",
            "sent": False,
            "published": False,
        }


class ResearchProposal(Strict):
    """A read-only evidence pointer, with no authority to change a strategy."""

    experiment_id: UUID
    experiment_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    strategy_id: Text
    strategy_version: Text
    operation_id: Text | None = None
    operation_version: Text | None = None
    platform: Text
    industry: Text
    query_type: Text
    article_features: dict[str, str | float | bool | None] = Field(default_factory=dict)
    execution_mode: Text
    sample_size: int = Field(ge=0)
    effect_estimate: float | None = None
    ci_95: tuple[float, float] | None = None
    negative_effects: tuple[str, ...] = ()
    safety_exceptions: tuple[str, ...] = ()
    environment: Literal["E0", "E1", "E2", "E3"]
    source: Literal["SIMULATED", "OFFLINE_LOCAL"]
    evidence_grade: Literal["RESEARCH_ONLY"] = "RESEARCH_ONLY"
    scope: Text
    data_at: AwareDatetime
    expires_at: AwareDatetime
    review_after: AwareDatetime
    promotable: Literal[False] = False

    @model_validator(mode="after")
    def review_bounds(self) -> "ResearchProposal":
        if not self.data_at <= self.review_after <= self.expires_at:
            raise ValueError(
                "Review date must lie within the evidence validity period."
            )
        if (self.operation_id is None) != (self.operation_version is None):
            raise ValueError("Operation and version must be paired.")
        if self.ci_95 is not None and (
            self.effect_estimate is None
            or not self.ci_95[0] <= self.effect_estimate <= self.ci_95[1]
        ):
            raise ValueError("Interval must describe the reported research effect.")
        return self
