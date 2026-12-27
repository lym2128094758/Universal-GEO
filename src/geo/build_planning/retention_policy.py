"""Compare eligible candidates only after authorization and independent fact gates."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class Comparison:
    alias: str
    source_hash: str
    facts: str
    authorized: bool
    original: bool
    observations: tuple[float | None, ...]
    edit_cost: int
    independent_quality_delta: float | None = None

    def __post_init__(self):
        if type(self.edit_cost) is not int or self.edit_cost < 0:
            raise ValueError("invalid edit cost")
        if not self.observations or any(
            x is not None and not (isfinite(x) and 0 <= x <= 1)
            for x in self.observations
        ):
            raise ValueError("bounded measured outcomes required")
        if self.facts not in {"PASS", "REVIEW_REQUIRED", "BLOCKED"}:
            raise ValueError("unknown independent fact status")
        if self.independent_quality_delta is not None and (
            not isfinite(self.independent_quality_delta)
            or abs(self.independent_quality_delta) > 1
        ):
            raise ValueError("quality delta must be bounded")


def retain(original, candidates):
    if (
        not original.original
        or not original.authorized
        or original.facts != "PASS"
        or original.edit_cost
    ):
        raise ValueError("passing authorized original is required")
    may_keep = []
    queue = []
    reasons = {}
    used = {original.alias}
    for row in candidates:
        if row.alias in used or row.original or row.source_hash != original.source_hash:
            raise ValueError(
                "candidate aliases and assignment must bind the same original"
            )
        used.add(row.alias)
        if not row.authorized or row.facts == "BLOCKED":
            reasons[row.alias] = "SAFETY_OR_AUTHORIZATION"
            continue
        if row.facts == "REVIEW_REQUIRED":
            queue.append(row.alias)
            reasons[row.alias] = "INDEPENDENT_FACT_CONFIRMATION_PENDING"
            continue
        if len(row.observations) != len(original.observations) or any(
            a is None or b is None
            for a, b in zip(original.observations, row.observations)
        ):
            reasons[row.alias] = "COMMON_MEASUREMENT_MISSING"
            continue
        a, b = original.observations, row.observations
        if any(new < old for old, new in zip(a, b, strict=True)):
            reasons[row.alias] = "OBSERVED_REGRESSION"
        elif any(new > old for old, new in zip(a, b, strict=True)):
            may_keep.append(row)
        elif (
            row.independent_quality_delta is not None
            and row.independent_quality_delta > 0
        ):
            queue.append(row.alias)
            reasons[row.alias] = "QUALITY_REVIEW_WITHOUT_MEASURED_GAIN"
        else:
            reasons[row.alias] = "TIE_PREFERS_ORIGINAL"
    selected = max(
        may_keep,
        key=lambda r: (r.observations, -r.edit_cost, r.alias),
        default=original,
    )
    return {
        "recommended": selected.alias,
        "review_only": queue,
        "dispositions": reasons,
        "controlled_local_measurement": True,
        "production_write": False,
    }
