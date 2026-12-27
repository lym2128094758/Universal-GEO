"""Research state predicates bound to article, timestamp and fact authorization."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class StateEvidence:
    name: str
    article_revision: str
    recorded_at: datetime
    evidence_id: str
    verified: bool
    valid_until: datetime | None = None
    required_authorization: str | None = None


def active_tags(evidence, *, article_revision, at, authorized):
    """A state supplied by the original source needs no invented operation history."""
    if at.utcoffset() is None:
        raise ValueError("state evaluation needs an aware timestamp")
    active = set()
    for row in evidence:
        if row.recorded_at.utcoffset() is None or (
            row.valid_until is not None and row.valid_until.utcoffset() is None
        ):
            raise ValueError("state evidence time is ambiguous")
        if (
            row.verified
            and row.article_revision == article_revision
            and row.recorded_at <= at
            and (row.valid_until is None or at < row.valid_until)
            and (
                row.required_authorization is None
                or row.required_authorization in authorized
            )
        ):
            active.add(row.name)
    return frozenset(active)


def prepare_shadow(problem, evidence, *, article_revision, at):
    """Populate the existing planner's state tags; leave frozen operation rules intact."""
    if problem.get("article") != article_revision:
        raise ValueError("article revision does not match the research problem")
    if problem.get("revocations"):
        raise ValueError("revocation requires rebuilding the research checkpoint")
    if problem.get("features"):
        raise ValueError("research states must be supplied through verified evidence")
    authorized = frozenset(problem.get("authorized", ()))
    return problem | {
        "features": sorted(
            active_tags(
                evidence,
                article_revision=article_revision,
                at=at,
                authorized=authorized,
            )
        ),
        "source": "LOCAL_PROXY",
    }
