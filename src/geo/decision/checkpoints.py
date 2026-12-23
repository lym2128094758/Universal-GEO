"""Recheck a historical search result before returning any candidate bytes."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from geo.decision.shadow_models import ArticleState, Budget, Result
from geo.verification.independent_shadow import VERSION, Evidence, audit
from geo.verification.plan002_layout import proven_layout


@dataclass(frozen=True)
class Authority:
    """Trusted current snapshot. Caller owns authorization and transaction scope."""

    tenant: UUID
    project: UUID
    at: datetime
    original: bytes
    original_access: bool
    budget: Budget
    active_strategies: frozenset[tuple[str, str]]
    model_version: str | None
    verifier_version: str
    facts: tuple[Evidence, ...] = ()


@dataclass(frozen=True)
class Selection:
    state: ArticleState | None
    checks: tuple[tuple[str, str], ...]


def _frozen(state: ArticleState) -> tuple[bytes, ...]:
    raw = state.content.encode()
    return tuple(raw[r.start : r.end] for r in state.protected)


def select_checkpoint(
    result: Result,
    current: Authority,
    *,
    read_retained: Callable[[ArticleState], bytes | None],
) -> Selection:
    """Walk the winning lineage only, including the original, until a live state passes."""
    nodes = {x.fingerprint: x for x in result.history}
    root = nodes[result.initial]
    if (
        current.at.utcoffset() is None
        or current.at < root.as_of
        or (root.tenant_id, root.project_id) != (current.tenant, current.project)
        or not current.original_access
        or sha256(current.original).hexdigest() != root.original_sha256
        or read_retained(root) != current.original
    ):
        return Selection(None, ((result.initial, "ORIGINAL_UNAVAILABLE"),))
    checks = []
    state = nodes[result.best]
    while state.parent is not None:
        digest = state.fingerprint
        applied = [
            (f.strategy, f.strategy_version)
            for f in result.feedback
            if f.selected and f.state_after in _ancestry(state, nodes)
        ]
        reason = None
        if (
            (state.tenant_id, state.project_id) != (current.tenant, current.project)
            or state.original_sha256 != root.original_sha256
            or read_retained(state) != state.content.encode()
        ):
            reason = "RETAINED_CHECKPOINT_UNAVAILABLE"
        elif len(applied) != len(state.applied) - len(root.applied) or not (
            set(applied) <= current.active_strategies
        ):
            reason = "STRATEGY_UNAVAILABLE"
        elif state.model_version != current.model_version:
            reason = "MODEL_VERSION_CHANGED"
        elif current.verifier_version != VERSION:
            reason = "VERIFIER_UNAVAILABLE"
        elif any(
            getattr(root.remaining, key) - getattr(state.remaining, key)
            > getattr(current.budget, key)
            for key in ("edits", "added", "cost", "steps")
        ):
            reason = "CURRENT_BUDGET_EXCEEDED"
        else:
            verified = audit(
                current.original,
                state.content.encode(),
                as_of=current.at,
                facts=current.facts,
                frozen_intact=_frozen(root) == _frozen(state),
            )
            exact_layout = (
                verified["status"] == "REVIEW_REQUIRED"
                and _frozen(root) == _frozen(state)
                and proven_layout(current.original, state.content.encode())
            )
            if verified["status"] != "PASS" and not exact_layout:
                reason = (
                    verified["status"]
                    + ":"
                    + ",".join(sorted({x["code"] for x in verified["findings"]}))
                )
        checks.append((digest, reason or "PASS"))
        if reason is None:
            return Selection(state, tuple(checks))
        state = nodes[state.parent]
    checks.append((root.fingerprint, "ORIGINAL_RETAINED"))
    return Selection(root, tuple(checks))


def _ancestry(state: ArticleState, nodes: dict[str, ArticleState]) -> set[str]:
    seen = set()
    while state.parent is not None:
        key = state.fingerprint
        if key in seen:
            raise ValueError("CHECKPOINT_LINEAGE_CYCLE")
        seen.add(key)
        state = nodes[state.parent]
    return seen
