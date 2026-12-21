"""PIT failure-rate aggregation over a trusted, normalized observation batch."""

import json
from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, model_validator
from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.features.scope import FeatureScope
from geo.shared.contracts.v1 import Surface


class SettledObservation(BaseModel):
    """An experiment adapter must preserve original timestamps and source identity."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    observation_id: UUID
    tenant_id: UUID
    project_id: UUID
    strategy_id: str
    strategy_version: str
    platform_id: str
    surface_type: Surface
    occurred_at: AwareDatetime
    available_at: AwareDatetime
    settled_at: AwareDatetime | None
    guardrail_failed: bool | None
    eligible: bool

    @model_validator(mode="after")
    def chronological(self) -> "SettledObservation":
        if self.available_at < self.occurred_at or (
            self.settled_at is not None and self.settled_at < self.occurred_at
        ):
            raise ValueError("Observation times precede the event.")
        return self


def failure_rate_30d(
    db: Connection,
    observations: Sequence[SettledObservation],
    tenant_id: UUID,
    scope: FeatureScope,
    decided_at: datetime,
) -> float | None:
    """Return the raw rate; dynamic_evidence performs the single sign conversion."""
    if scope.kind != "STRATEGY_CONTEXT" or decided_at.utcoffset() is None:
        raise ValueError("A strategy context and timezone-aware cutoff are required.")
    if len({row.observation_id for row in observations}) != len(observations):
        raise ValueError("Duplicate observation identities are ambiguous.")
    return db.scalar(
        text("""
        SELECT avg(CAST(guardrail_failed AS int))::double precision
        FROM jsonb_to_recordset(CAST(:observations AS jsonb)) AS obs(
          tenant_id uuid, project_id uuid, strategy_id text, strategy_version text, platform_id text,
          surface_type text, occurred_at timestamptz, settled_at timestamptz,
          available_at timestamptz, guardrail_failed boolean, eligible boolean)
        WHERE tenant_id=:tenant AND project_id=:project AND strategy_id=:strategy
          AND strategy_version=:strategy_version AND platform_id=:platform AND surface_type=:surface
          AND eligible AND guardrail_failed IS NOT NULL
          AND occurred_at >= CAST(:cutoff AS timestamptz) - INTERVAL '720 hours'
          AND occurred_at <= :cutoff AND available_at <= :cutoff AND settled_at <= :cutoff
    """),
        {
            "observations": json.dumps(
                [row.model_dump(mode="json") for row in observations]
            ),
            "tenant": tenant_id,
            "project": scope.project_id,
            "strategy": scope.strategy_id,
            "strategy_version": scope.strategy_version,
            "platform": scope.platform_id,
            "surface": scope.surface_type,
            "cutoff": decided_at,
        },
    )
