"""Point-in-time shadow feedback for real paired observations."""

from dataclasses import asdict, dataclass
from datetime import datetime
from math import isfinite
from statistics import fmean


@dataclass(frozen=True, slots=True)
class Feedback:
    family: str
    source_version: str
    operation: str
    decided_at: datetime
    feature_available_at: datetime
    settled_at: datetime
    valid_until: datetime
    before: float
    after: float
    cost: float
    evidence: str
    authorization_id: str | None = None
    propensity: float | None = None

    def __post_init__(self):
        times = (
            self.decided_at,
            self.feature_available_at,
            self.settled_at,
            self.valid_until,
        )
        if any(t.utcoffset() is None for t in times):
            raise ValueError("all lifecycle times must be aware")
        if (
            not self.feature_available_at
            <= self.decided_at
            <= self.settled_at
            < self.valid_until
        ):
            raise ValueError("feedback would leak a future feature or has no validity")
        if (
            not all(isfinite(v) for v in (self.before, self.after, self.cost))
            or self.cost < 0
        ):
            raise ValueError("invalid measured effect and cost")
        if self.evidence not in {
            "LOCAL_LEXICAL",
            "LOCAL_MODEL_CITATION",
            "INDEPENDENT_SEMANTIC_REVIEW",
        }:
            raise ValueError("unsupported research evidence type")
        if self.propensity is not None and (
            not isfinite(self.propensity) or not 0 < self.propensity <= 1
        ):
            raise ValueError("invalid propensity")


def point_in_time(rows, *, before, exclude_families=(), revoked=()):
    if before.utcoffset() is None:
        raise ValueError("training cutoff must be aware")
    excluded = set(exclude_families)
    return [
        r
        for r in rows
        if r.family not in excluded
        and r.settled_at < before < r.valid_until
        and r.authorization_id not in revoked
    ]


def observed_values(rows):
    units = {}
    for row in rows:
        key = (row.operation, row.evidence, row.family)
        units.setdefault(key, []).append(row)
    groups = {}
    for (operation, evidence, family), members in units.items():
        value = fmean(row.after - row.before for row in members)
        cost = fmean(row.cost for row in members)
        groups.setdefault((operation, evidence), []).append((family, value, cost))
    return [
        {
            "operation": op,
            "evidence": grade,
            "independent_families": len(families),
            "family_weighted_mean": fmean(v for _, v, _ in families),
            "negative_families": sum(v < 0 for _, v, _ in families),
            "positive_families": sum(v > 0 for _, v, _ in families),
            "mean_cost": fmean(c for _, _, c in families),
            "causal_effect": None,
            "platform_lift": None,
        }
        for (op, grade), families in sorted(groups.items())
    ]


def serialize(row):
    return {
        key: (value.isoformat() if isinstance(value, datetime) else value)
        for key, value in asdict(row).items()
    }
