"""Public request shape with an explicitly simulation-only contextual overlay."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from geo.decision.gating import Mode
from geo.shared.contracts.v1 import Surface

Flag = bool | None


class SimulationContext(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    has_structured_summary: Flag = None
    existing_conclusion: Flag = None
    protected_genre: Flag = None
    protected_lead: Flag = None
    protected_heading: Flag = None
    high_traffic: Flag = None
    stable_citations: Flag = None
    has_definition: Flag = None
    uncovered_subquery: Flag = None
    has_price: Flag = None
    unique_fact_gap: Flag = None
    requires_boundary: Flag = None
    terminology_conflict: Flag = None
    topic_mismatch: Flag = None
    multiple_intents: Flag = None
    format_mismatch: Flag = None
    validated_zero_traffic: Flag = None
    restructure_needed: Flag = None
    merge_validated: Flag = None
    critical_context_missing: Flag = None


class BudgetLimits(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    steps: Annotated[int, Field(ge=0, le=3)] = 3
    edit_basis_points: Annotated[int, Field(ge=0, le=2000)] = 2000
    added_chars: Annotated[int, Field(ge=0, le=700)] = 700
    cost_cny_1e4: Annotated[int, Field(ge=0, le=1000)] = 1000


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    project_id: UUID
    article_version_id: UUID
    feature_snapshot_id: UUID
    platform_id: Literal["deepseek"] = "deepseek"
    surface_type: Surface = "consumer_web"
    query_id: UUID | None = None
    query_intent: (
        Literal[
            "definition",
            "comparison",
            "howto",
            "troubleshooting",
            "review",
            "information",
            "other",
        ]
        | None
    ) = None
    optimization_mode: (
        Literal[
            "SOURCE_PRESERVING",
            "SOURCE_SEMANTIC",
            "KNOWLEDGE_ENHANCED",
            "SOURCE_OPEN_R1",
        ]
        | None
    ) = None
    semantic_query: Annotated[str, Field(min_length=2, max_length=256)] | None = None
    semantic_legacy_replay: bool = False
    mode: Mode = "OFFLINE_SIMULATION"
    experiment_id: UUID | None = None
    experiment_version: Annotated[str, Field(min_length=1, max_length=100)] | None = (
        None
    )
    budget: BudgetLimits = Field(default_factory=BudgetLimits)
    simulation_context: SimulationContext | None = None

    @model_validator(mode="after")
    def mode_inputs(self) -> "DecisionRequest":
        if self.semantic_legacy_replay and self.optimization_mode != "SOURCE_SEMANTIC":
            raise ValueError("Legacy replay requires the isolated semantic profile.")
        if self.optimization_mode is not None and self.mode != "OFFLINE_SIMULATION":
            raise ValueError("Explicit optimization profiles are isolation-only.")
        if self.semantic_query is not None and self.optimization_mode not in {
            "SOURCE_SEMANTIC",
            "SOURCE_OPEN_R1",
        }:
            raise ValueError("Semantic query belongs to the isolated semantic profile.")
        if self.optimization_mode == "SOURCE_OPEN_R1" and (
            not self.semantic_query
            or not self.query_id
            or self.simulation_context is not None
        ):
            raise ValueError("R1 requires a retained query and real observations.")
        experiment_fields = (self.experiment_id, self.experiment_version)
        if self.mode == "CONTROLLED_EXPERIMENT" and not all(experiment_fields):
            raise ValueError(
                "Controlled experimentation requires an experiment ID and version."
            )
        if self.mode != "CONTROLLED_EXPERIMENT" and any(experiment_fields):
            raise ValueError(
                "Experiment binding is exclusive to controlled experimentation."
            )
        if self.mode != "OFFLINE_SIMULATION" and (
            self.simulation_context is not None or self.query_intent is not None
        ):
            raise ValueError("Caller supplied assertions are simulation-only.")
        return self
