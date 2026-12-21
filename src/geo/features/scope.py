"""Bounded identity and computation provenance for scoped feature storage."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from geo.shared.contracts.v1 import Surface

Key = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)
]
DIMENSIONS = {
    "ARTICLE": set(),
    "ARTICLE_VERSION": set(),
    "QUERY": {"query_id", "query_version"},
    "PLATFORM": {"platform_id", "surface_type"},
    "QUERY_PLATFORM": {"query_id", "query_version", "platform_id", "surface_type"},
    "STRATEGY_CONTEXT": {
        "strategy_id",
        "strategy_version",
        "platform_id",
        "surface_type",
    },
}


class FeatureScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[
        "ARTICLE",
        "ARTICLE_VERSION",
        "QUERY",
        "PLATFORM",
        "QUERY_PLATFORM",
        "STRATEGY_CONTEXT",
    ]
    project_id: UUID
    query_id: UUID | None = None
    query_version: Key | None = None
    platform_id: Key | None = None
    surface_type: Surface | None = None
    strategy_id: Key | None = None
    strategy_version: Key | None = None
    model_snapshot_id: Key | None = None
    embedding_space_id: Key | None = None
    computation_profile: Key = "diagnosis-v1"

    @model_validator(mode="after")
    def check_dimensions(self) -> "FeatureScope":
        supplied = {
            key
            for key in set.union(*DIMENSIONS.values())
            if getattr(self, key) is not None
        }
        if supplied != DIMENSIONS[self.kind]:
            raise ValueError("Missing or irrelevant identity dimensions.")
        return self


class Computation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    method: Literal["deterministic_rule", "heuristic", "neural", "mock"]
    device: Literal["cpu", "cuda", "remote"]
    validation: Literal[
        "unverified", "smoke_tested", "contract_verified", "quality_validated"
    ]
    mode: Literal["DIAGNOSTIC", "PRODUCTION", "EXPERIMENT", "SHADOW_BACKFILL"] = (
        "DIAGNOSTIC"
    )
    is_fallback: bool = False
    fallback_reason: Key | None = None

    @model_validator(mode="after")
    def check_mode(self) -> "Computation":
        if self.is_fallback != (self.fallback_reason is not None):
            raise ValueError("An explicit fallback requires a reason.")
        if self.mode == "PRODUCTION" and (
            self.method in {"mock", "heuristic"}
            or self.is_fallback
            or self.validation not in {"contract_verified", "quality_validated"}
            or (self.method == "neural" and self.validation != "quality_validated")
        ):
            raise ValueError("Unqualified feature computation cannot enter production.")
        return self
