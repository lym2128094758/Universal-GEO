"""Strict frozen-generation response and isolated run request."""

from typing import Annotated, Literal
from uuid import UUID

from jsonschema import Draft202012Validator, FormatChecker
from pydantic import BaseModel, ConfigDict, Field, model_validator

from geo.shared.contracts.v1 import BlockEdit, GenerationResult


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class EditProposal(Strict):
    block_id: UUID
    action: Literal["replace", "insert_after"]
    new_text: Annotated[str, Field(min_length=1, max_length=8192)]


class LLMControlledEditResponse(Strict):
    plan_id: UUID
    edits: Annotated[list[EditProposal], Field(min_length=1, max_length=18)]
    cited_fact_ids: Annotated[list[UUID], Field(max_length=40)]
    self_check_frozen_intact: Annotated[bool, Field(strict=True)]

    @model_validator(mode="after")
    def unique_targets(self) -> "LLMControlledEditResponse":
        if len({p.block_id for p in self.edits}) != len(self.edits):
            raise ValueError("Duplicate edit target.")
        if len(set(self.cited_fact_ids)) != len(self.cited_fact_ids):
            raise ValueError("Duplicate claim citation.")
        return self


class FrozenResultEdit(BlockEdit):
    model_config = ConfigDict(extra="forbid")
    action: Literal["replace", "insert_after"]


class FrozenGenerationResult(GenerationResult):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    edits: list[FrozenResultEdit]


class GenerateRequest(Strict):
    project_id: UUID
    plan_id: UUID
    external_material_id: UUID | None = None
    expected_plan_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


RESPONSE_SCHEMA = LLMControlledEditResponse.model_json_schema()
Draft202012Validator.check_schema(RESPONSE_SCHEMA)
RESPONSE_VALIDATOR = Draft202012Validator(
    RESPONSE_SCHEMA, format_checker=FormatChecker()
)
