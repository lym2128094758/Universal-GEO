"""Read-only applicability and freshness guards over the frozen lifecycle."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from geo.domain.state_machines import StrategyLifecycle


class ReviewReason(StrEnum):
    NOT_YET_VALID = "NOT_YET_VALID"
    EXPIRED_AUTHORIZATION = "EXPIRED_AUTHORIZATION"
    REVIEW_DUE = "REVIEW_DUE"
    NEVER_VERIFIED = "NEVER_VERIFIED"
    STALE_EVIDENCE = "STALE_EVIDENCE"
    PLATFORM_MODEL_CHANGED = "PLATFORM_MODEL_CHANGED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    EFFECT_DECAY = "EFFECT_DECAY"
    PROVEN_HARM = "PROVEN_HARM"
    CONSENT_REVOKED = "CONSENT_REVOKED"
    EMERGENCY_SUSPENSION = "EMERGENCY_SUSPENSION"


@dataclass(frozen=True)
class StrategyPolicy:
    version: int
    valid_from: datetime
    valid_until: datetime
    source_reference: str
    last_verified_at: datetime | None = None
    next_review_at: datetime | None = None
    evidence_window_seconds: int | None = None
    model_version_scope: tuple[str, ...] = ()
    review_required: bool = False
    suspension_reason: str | None = None

    def __post_init__(self):
        dates = (
            self.valid_from,
            self.valid_until,
            self.last_verified_at,
            self.next_review_at,
        )
        if (
            self.version < 1
            or not self.source_reference.strip()
            or any(at is not None and at.utcoffset() is None for at in dates)
            or self.valid_from >= self.valid_until
            or (
                self.evidence_window_seconds is not None
                and self.evidence_window_seconds <= 0
            )
        ):
            raise ValueError("Invalid strategy policy.")


def freshness(
    policy: StrategyPolicy, decided_at: datetime, model_version: str | None
) -> tuple[str, ...]:
    if decided_at.utcoffset() is None:
        raise ValueError("Decision time must have a timezone.")
    reasons = []
    if decided_at < policy.valid_from:
        reasons.append(ReviewReason.NOT_YET_VALID)
    if decided_at >= policy.valid_until:
        reasons.append(ReviewReason.EXPIRED_AUTHORIZATION)
    if policy.review_required or (
        policy.next_review_at and decided_at >= policy.next_review_at
    ):
        reasons.append(ReviewReason.REVIEW_DUE)
    if policy.suspension_reason:
        reasons.append(policy.suspension_reason)
    if policy.model_version_scope and model_version not in policy.model_version_scope:
        reasons.append(ReviewReason.PLATFORM_MODEL_CHANGED)
    if policy.last_verified_at is None or policy.last_verified_at > decided_at:
        reasons.append(ReviewReason.NEVER_VERIFIED)
    elif policy.evidence_window_seconds and (
        decided_at - policy.last_verified_at
        > timedelta(seconds=policy.evidence_window_seconds)
    ):
        reasons.append(ReviewReason.STALE_EVIDENCE)
    return tuple(dict.fromkeys(map(str, reasons)))


def production_state(status: StrategyLifecycle) -> bool:
    return status in {StrategyLifecycle.S8_PRODUCTION, StrategyLifecycle.S9_MONITORING}
