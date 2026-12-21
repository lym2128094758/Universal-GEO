"""Provenance and approval eligibility are separate from a strategy definition."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from geo.features.pit import visible_at
from geo.shared.contracts.enums import EvidenceLevel


class EvidenceKind(StrEnum):
    DIRECT_RANDOMIZED = "DIRECT_RANDOMIZED"
    COMBINATION_EXPERIMENT = "COMBINATION_EXPERIMENT"
    LIVE_OBSERVATIONAL = "LIVE_OBSERVATIONAL"
    SIMULATED_RAG = "SIMULATED_RAG"
    OFFICIAL_DOCUMENTATION = "OFFICIAL_DOCUMENTATION"
    ENGINEERING_INFERENCE = "ENGINEERING_INFERENCE"
    UNVERIFIED_HYPOTHESIS = "UNVERIFIED_HYPOTHESIS"


@dataclass(frozen=True)
class EvidenceReference:
    source_id: str
    kind: EvidenceKind
    strategy_id: str
    strategy_version: str
    platform_id: str
    available_at: datetime
    project_experiment_id: UUID | None = None
    project_approval_id: UUID | None = None
    level: EvidenceLevel | None = None
    replicated: bool = False
    title: str | None = None
    author: str | None = None
    publication_year: int | None = None
    source_url: str | None = None
    table_number: str | None = None
    intervention: str | None = None
    metric: str | None = None
    sample_size: int | None = None
    effect_estimate: float | None = None
    uncertainty: str | None = None
    applicability_scope: str | None = None
    limitations: str | None = None


def production_evidence(
    items: tuple[EvidenceReference, ...],
    strategy_id: str,
    version: str,
    platform_id: str,
    decided_at: datetime,
) -> bool:
    return any(
        item.kind == EvidenceKind.DIRECT_RANDOMIZED
        and item.level == EvidenceLevel.E4
        and item.replicated
        and item.project_experiment_id is not None
        and item.project_approval_id is not None
        and (item.strategy_id, item.strategy_version, item.platform_id)
        == (strategy_id, version, platform_id)
        and visible_at(item.available_at, decided_at)
        for item in items
    )
