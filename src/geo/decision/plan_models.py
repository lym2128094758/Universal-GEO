"""Strict V1.0 wire plan and versioned WP11 handoff models."""

import json
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID

from jsonschema import Draft202012Validator, FormatChecker
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from geo.shared.contracts.v1 import OptimizationPlan, OptimizationStep

StrategyID = Annotated[str, Field(pattern=r"^STR_CORE_(000[1-9]|001[0-8])$")]
BlockID = Annotated[
    str,
    Field(
        pattern=r"^(B[0-9]+|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$"
    ),
]
Limit = Annotated[int, Field(strict=True, ge=0, le=10**9)]
Ratio = Annotated[float, Field(strict=True, ge=0, le=1, allow_inf_nan=False)]


class PlanStep(OptimizationStep):
    model_config = ConfigDict(extra="forbid", frozen=True)
    step_order: Annotated[int, Field(strict=True, gt=0)]
    strategy_id: StrategyID
    target_block_ids: list[BlockID]
    instruction: Annotated[str, Field(min_length=1, max_length=1000)]

    @model_validator(mode="after")
    def check_targets(self) -> "PlanStep":
        if len(self.target_block_ids) != len(set(self.target_block_ids)):
            raise ValueError("Duplicate target block.")
        return self


class WirePlan(OptimizationPlan):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    trace_id: UUID
    max_edit_ratio: Ratio
    immutable_block_ids: list[BlockID]
    ordered_steps: list[PlanStep]

    @model_validator(mode="after")
    def check_order(self) -> "WirePlan":
        if [s.step_order for s in self.ordered_steps] != list(
            range(1, len(self.ordered_steps) + 1)
        ):
            raise ValueError("Steps must be consecutive and ordered.")
        unique = (
            self.immutable_block_ids,
            self.authorized_fact_ids,
            [
                (s.strategy_id, tuple(s.target_block_ids), s.instruction)
                for s in self.ordered_steps
            ],
        )
        if any(len(items) != len(set(items)) for items in unique):
            raise ValueError("Repeated plan entry.")
        return self


PLAN_SCHEMA = WirePlan.model_json_schema()
Draft202012Validator.check_schema(PLAN_SCHEMA)
_PLAN_VALIDATOR = Draft202012Validator(PLAN_SCHEMA, format_checker=FormatChecker())


def validate_wire(value: dict) -> WirePlan:
    _PLAN_VALIDATOR.validate(value)
    return WirePlan.model_validate(value)


def digest(value: dict) -> str:
    encoded = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
    return sha256(encoded.encode("utf-8")).hexdigest()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class ScopedPlan(StrictModel):
    project_id: UUID


class SlotRestriction(StrictModel):
    step_order: Annotated[StrictInt, Field(gt=0)]
    target_block_ids: list[BlockID] | None = None
    max_changed_chars: Limit | None = None

    @model_validator(mode="after")
    def check_scope(self) -> "SlotRestriction":
        if self.target_block_ids is not None and (
            not self.target_block_ids
            or len(self.target_block_ids) != len(set(self.target_block_ids))
        ):
            raise ValueError("Target restriction must list distinct blocks.")
        if self.target_block_ids is None and self.max_changed_chars is None:
            raise ValueError("Empty restriction.")
        return self


class Override(StrictModel):
    slots: list[SlotRestriction] = Field(default_factory=list, max_length=18)
    edit_basis_points: Annotated[Limit, Field(le=10000)] | None = None
    added_chars: Limit | None = None
    cost_cny_1e4: Limit | None = None

    @model_validator(mode="after")
    def check_slots(self) -> "Override":
        if len({slot.step_order for slot in self.slots}) != len(self.slots):
            raise ValueError("Duplicate step restriction.")
        return self


class ReviewRequest(ScopedPlan):
    action: Literal["APPROVE", "REJECT", "OVERRIDE"]
    plan_id: UUID
    expected_plan_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    reason: Annotated[str, Field(min_length=1, max_length=2000, pattern=r"\S")]
    changes: Override | None = None

    @model_validator(mode="after")
    def check_override(self) -> "ReviewRequest":
        if (self.action == "OVERRIDE") != (self.changes is not None):
            raise ValueError("Only an override carries restrictions.")
        return self


class SlotBudget(StrictModel):
    edit_basis_points: Annotated[Limit, Field(le=10000)]
    max_changed_chars: Limit
    max_added_chars: Limit
    cost_cny_1e4: Limit


class BoundSlot(StrictModel):
    step_order: Annotated[StrictInt, Field(gt=0)]
    strategy_id: StrategyID
    strategy_version: Annotated[str, Field(pattern=r"^\d+\.\d+\.\d+$")]
    operation_id: Annotated[
        str,
        Field(
            pattern=r"^(?:OP_(0[1-9]|1[0-8])[A-E]|ISO_AUDIENCE_LAYOUT_001|ISO_SEMANTIC_(000[123]|001[04]))$"
        ),
    ]
    operation_version: Annotated[str, Field(pattern=r"^\d+\.\d+\.\d+$")]
    operation_state: Literal["DEFINITION_ONLY", "BYTE_IDENTITY"]
    kind: Literal["lead_replace", "replace", "heading_replace", "insert_after"]
    target_block_ids: Annotated[list[BlockID], Field(min_length=1)]
    allowed_fact_ids: list[UUID]
    protected_entities: list[str]
    forbidden_changes: list[str]
    parameter_values: dict[str, str | bool | int | float]
    preconditions: list[str]
    verification_requirements: list[str]
    expected_output_type: Literal["BLOCK_PATCH_PROPOSAL"]
    blocked_reasons: list[str]
    budget: SlotBudget
    depends_on_steps: list[StrictInt]
