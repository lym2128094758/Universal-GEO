"""Contracts for future evidence-bound proposals. L2/L3 have no admission policy yet."""

from enum import StrEnum
from typing import Protocol
from uuid import UUID

from pydantic import Field, model_validator

from geo.generation.generation_models import Strict


class EditLevel(StrEnum):
    L0 = "L0"
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"


class EvidenceSpan(Strict):
    version_id: UUID
    block_id: UUID
    byte_start: int = Field(ge=0)
    byte_end: int = Field(gt=0)

    @model_validator(mode="after")
    def check_range(self) -> "EvidenceSpan":
        if self.byte_end <= self.byte_start:
            raise ValueError("Evidence span must be nonempty.")
        return self


class Claim(Strict):
    claim_id: UUID
    span: EvidenceSpan
    important: bool | None = None


class Alignment(Strict):
    candidate_claims: tuple[UUID, ...] = Field(min_length=1)
    source_claims: tuple[UUID, ...] = ()
    source_spans: tuple[EvidenceSpan, ...] = ()
    approved_claim_ids: tuple[UUID, ...] = ()


class EvidenceEdit(Strict):
    plan_id: UUID
    level: EditLevel
    allowed_ranges: tuple[EvidenceSpan, ...]
    original_claims: tuple[Claim, ...]
    candidate_claims: tuple[Claim, ...]
    alignment: tuple[Alignment, ...]


class Assessment(Strict):
    facts_consistent: bool | None = None
    qualifiers_consistent: bool | None = None
    important_information_covered: bool | None = None
    independent_semantics_verified: bool | None = None
    human_review_required: bool = True
    quality_codes: tuple[str, ...] = ()


class EvidenceEditEvaluator(Protocol):
    def evaluate(self, edit: EvidenceEdit) -> Assessment: ...
