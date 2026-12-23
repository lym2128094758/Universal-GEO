"""Read-only sequential planning around independently checked byte edits."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import StrEnum

from geo.decision import solver_cpsat
from geo.decision.shadow_models import (
    Action,
    ArticleState,
    Assessment,
    Attempt,
    Budget,
    Feedback,
    Kind,
    Region,
    Result,
    Verification,
)
from geo.document_processing.ir import DocumentIR, parse_document


class Method(StrEnum):
    NO_OP = "NO_OP"
    STATIC_CP_SAT = "STATIC_CP_SAT"
    GREEDY = "GREEDY"
    ROLLING_CP_SAT = "ROLLING_CP_SAT"
    BEAM = "BEAM"
    EXHAUSTIVE = "EXHAUSTIVE"


_METRICS = frozenset(
    {
        "answer_support",
        "necessary_fact_coverage",
        "unique_evidence_coverage",
        "fidelity",
        "qualifier_retention",
        "query_match",
        "retrieval_rank",
        "duplication",
        "fact_risk",
        "structure_risk",
    }
)
_EDIT_KINDS = frozenset({Kind.SIMULATED, Kind.VERIFIED_REPLAY})


@dataclass(frozen=True)
class Objective:
    """Explicit research weights. Post-hoc observations are intentionally outside this API."""

    version: str
    weights: tuple[tuple[str, float], ...]
    edit_weight: float = 0
    model_weight: float = 0

    def score(self, root: ArticleState, state: ArticleState) -> float:
        current = dict(state.assessment.proxy)
        initial = dict(root.assessment.proxy)
        # Missing metrics contribute no *difference*. They are not assigned an observed zero.
        common = sum(
            weight * (current[name] - initial[name])
            for name, weight in self.weights
            if current.get(name) is not None and initial.get(name) is not None
        )
        return round(
            common
            - self.edit_weight * (root.remaining.edits - state.remaining.edits)
            - self.model_weight * (root.remaining.cost - state.remaining.cost),
            10,
        )

    def __post_init__(self):
        from math import isfinite

        if (
            not self.version
            or not {name for name, _ in self.weights} <= _METRICS
            or len({name for name, _ in self.weights}) != len(self.weights)
            or not all(isfinite(w) for _, w in self.weights)
            or any(
                not isfinite(w) or w < 0 for w in (self.edit_weight, self.model_weight)
            )
        ):
            raise ValueError("Invalid research objective.")


@dataclass(frozen=True)
class Limits:
    depth: int = 4
    width: int = 4
    evaluations: int = 200
    minimum_gain: float = 0.0

    def __post_init__(self):
        if not (
            0 <= self.depth <= 20
            and 1 <= self.width <= 100
            and 1 <= self.evaluations <= 5000
        ):
            raise ValueError("Invalid bounded search size.")


@dataclass(frozen=True)
class Ports:
    offers: Callable[[ArticleState, DocumentIR], Iterable[Action]]
    analyze: Callable[[ArticleState, DocumentIR], Assessment]
    verify: Callable[[ArticleState, Action, str, DocumentIR], Verification]


def parse_state(state: ArticleState, content: str) -> DocumentIR:
    return parse_document(
        content.encode(),
        "markdown",
        version_id=state.current_version or state.original_version,
        tenant_id=state.tenant_id,
        source_uri=f"SHADOW:{state.original_sha256}",
        parser_version="wp08-ir-3",
    )


def _cost(action: Action) -> tuple[int, int, int]:
    sizes = [
        (len(edit.before.encode()), len(edit.after.encode())) for edit in action.edits
    ]
    return (
        sum(max(before, after) for before, after in sizes),
        sum(max(0, after - before) for before, after in sizes),
        action.declared_cost,
    )


def _eligible(state: ArticleState, action: Action, simulate: bool) -> str | None:
    if "FACT_DISPUTE" in state.assessment.issues:
        return "FACT_DISPUTE"
    if not action.recalled or not action.eligible:
        return action.reason or "NOT_ELIGIBLE"
    if action.kind not in _EDIT_KINDS:
        return action.kind.value
    if action.kind == Kind.SIMULATED and not simulate:
        return "SIMULATION_DISABLED"
    if action.expected_digest != state.content_digest:
        return "STALE_ARTICLE"
    if action.addressed_issue and action.addressed_issue not in state.assessment.issues:
        return "ISSUE_ALREADY_RESOLVED"
    if set(action.prohibited_if) & set(state.assessment.issues):
        return "PROHIBITED_STATE"
    if action.id in state.applied:
        return "ALREADY_APPLIED"
    if set(action.conflicts) & set(state.applied):
        return "ACTION_CONFLICT"
    if set(action.requires_actions) - set(state.applied):
        return "ACTION_PREREQUISITE"
    providers = {e.key for e in state.assessment.evidence if e.usable(state.as_of)}
    if set(action.requires_evidence) - providers:
        return "EVIDENCE_MISSING_OR_REVOKED"
    if any(
        used > available
        for used, available in zip(
            (*_cost(action), 1),
            (
                state.remaining.edits,
                state.remaining.added,
                state.remaining.cost,
                state.remaining.steps,
            ),
            strict=True,
        )
    ):
        return "BUDGET_EXHAUSTED"
    return None


def _patch(state: ArticleState, action: Action) -> tuple[str, tuple[Region, ...]]:
    raw = state.content.encode()
    end = 0
    prior_at = -1
    pieces: list[bytes] = []
    replacements = []
    for edit in sorted(action.edits, key=lambda e: e.at):
        before, after = edit.before.encode(), edit.after.encode()
        stop = edit.at + len(before)
        if (
            edit.at < end
            or edit.at == prior_at
            or stop > len(raw)
            or raw[edit.at : stop] != before
        ):
            raise ValueError("STALE_OR_OVERLAPPING_PATCH")
        raw[: edit.at].decode()
        raw[:stop].decode()
        if any(
            edit.at < r.end and (stop > r.start or edit.at == r.start)
            for r in state.protected
        ):
            raise ValueError("FROZEN_REGION")
        pieces.extend((raw[end : edit.at], after))
        replacements.append((stop, len(after) - len(before)))
        end, prior_at = stop, edit.at
    pieces.append(raw[end:])
    shifted = tuple(
        Region(start=r.start + shift, end=r.end + shift)
        for r in state.protected
        for shift in [sum(delta for stop, delta in replacements if stop <= r.start)]
    )
    return b"".join(pieces).decode(), shifted


def _verified_scope(proof: Verification, state: ArticleState, text: str) -> bool:
    from hashlib import sha256

    return bool(
        proof.mode == "ISOLATED_WP13"
        and proof.wp11_approval
        and proof.wp12_receipt
        and proof.wp13_receipt
        and proof.candidate_version
        and proof.verified_parent == state.content_digest
        and proof.verified_digest == sha256(text.encode()).hexdigest()
        and (proof.tenant_id, proof.project_id) == (state.tenant_id, state.project_id)
    )


def transition(
    state: ArticleState,
    action: Action,
    ports: Ports,
    *,
    simulate: bool,
) -> tuple[ArticleState | None, Attempt]:
    """Reparse and re-evaluate every proposal before advancing the accepted article."""
    basic = {"state": state.fingerprint, "action": action.id, "kind": action.kind}
    if reason := _eligible(state, action, simulate):
        return None, Attempt(**basic, status=reason)
    try:
        text, protected = _patch(state, action)
    except UnicodeError:
        return None, Attempt(**basic, status="INVALID_UTF8_BOUNDARY")
    except ValueError as exc:
        return None, Attempt(**basic, status=str(exc))
    from hashlib import sha256

    digest = sha256(text.encode()).hexdigest()
    if digest in (*state.previous_digests, state.content_digest):
        return None, Attempt(**basic, status="STATE_REPEATED")
    parsed = parse_state(state, text)
    proof = ports.verify(state, action, text, parsed)
    if (
        proof.status != "PASS"
        or (
            action.kind == Kind.VERIFIED_REPLAY
            and not _verified_scope(proof, state, text)
        )
        or (action.kind == Kind.SIMULATED and proof.mode != "SIMULATED")
    ):
        return None, Attempt(
            **basic,
            status="HUMAN_REVIEW"
            if proof.status == "REVIEW"
            else "VERIFICATION_BLOCKED",
            verification=proof,
        )
    assessment = ports.analyze(state, parsed)
    if assessment.quality != "CLEAR":
        return None, Attempt(
            **basic,
            status="HUMAN_REVIEW"
            if assessment.quality == "REVIEW"
            else "QUALITY_BLOCKED",
            verification=proof,
        )
    edits, added, cost = _cost(action)
    new = ArticleState.model_validate(
        state.model_dump()
        | {
            "parent": state.fingerprint,
            "content": text,
            "protected": protected,
            "current_version": proof.candidate_version
            if action.kind == Kind.VERIFIED_REPLAY
            else None,
            "applied": (*state.applied, action.id),
            "previous_digests": (*state.previous_digests, state.content_digest),
            "remaining": Budget(
                edits=state.remaining.edits - edits,
                added=state.remaining.added - added,
                cost=state.remaining.cost - cost,
                steps=state.remaining.steps - 1,
            ),
            "assessment": assessment,
        }
    )
    provider_keys = set(action.requires_evidence)
    providers = tuple(
        (e.key, e.origin, e.reference)
        for e in state.assessment.evidence
        if e.key in provider_keys and e.usable(state.as_of)
    )
    return new, Attempt(
        **basic,
        status="ACCEPTED",
        next_state=new.fingerprint,
        evidence_providers=providers,
        verification=proof,
    )


def _cp(state: ArticleState, candidates: tuple[Action, ...], depth: int) -> dict:
    ids = {a.id for a in candidates}
    requires = {
        (before, a.id)
        for a in candidates
        for before in a.requires_actions
        if before in ids
    }
    conflicts = {
        tuple(sorted((a.id, other)))
        for a in candidates
        for other in a.conflicts
        if other in ids and other != a.id
    }
    opts = tuple(
        solver_cpsat.Option(a.id, a.prior_gain, i, *_cost(a))
        for i, a in enumerate(candidates)
    )
    return solver_cpsat.optimize(
        opts,
        solver_cpsat.Budget(
            min(depth, state.remaining.steps),
            state.remaining.edits,
            state.remaining.added,
            state.remaining.cost,
        ),
        solver_cpsat.Constraints(
            requires=tuple(sorted(requires)), excludes=tuple(sorted(conflicts))
        ),
    )


def _order(root: ArticleState, objective: Objective, state: ArticleState) -> tuple:
    return (
        -objective.score(root, state),
        len(state.applied),
        state.applied,
        state.fingerprint,
    )


def _stop(reasons: list[str], state: ArticleState) -> str:
    if not state.remaining.steps:
        return "BUDGET_EXHAUSTED"
    for reason in (
        "FACT_DISPUTE",
        "QUALITY_BLOCKED",
        "VERIFICATION_BLOCKED",
        "HUMAN_REVIEW",
        "STATE_REPEATED",
        "EVIDENCE_MISSING_OR_REVOKED",
        "BUDGET_EXHAUSTED",
        "TECHNICAL",
        "NEED_FACTS",
    ):
        if reason in reasons:
            return reason
    return "NO_SAFE_ACTION"


def run(
    root: ArticleState,
    ports: Ports,
    objective: Objective,
    method: Method,
    *,
    limits: Limits = Limits(),
    simulate: bool = False,
) -> Result:
    """Produce an auditable shadow comparison with no production side effects."""
    best = root
    states = {root.fingerprint: root}
    attempts: list[Attempt] = []
    offered: dict[tuple[str, str], Action] = {}
    frontier = [root]
    fixed: list[str] = []
    solver_statuses: list[str] = []
    evaluated = pruned = 0
    stop = "PRESERVE_ORIGINAL" if method == Method.NO_OP else "MAX_DEPTH"
    for depth in range(limits.depth if method != Method.NO_OP else 0):
        children = []
        reasons = []
        budget_hit = False
        for state in frontier:
            if state.assessment.quality != "CLEAR":
                reasons.append(
                    "HUMAN_REVIEW"
                    if state.assessment.quality == "REVIEW"
                    else "QUALITY_BLOCKED"
                )
                continue
            options = tuple(
                sorted(
                    ports.offers(state, parse_state(state, state.content)),
                    key=lambda a: a.id,
                )
            )
            if len({a.id for a in options}) != len(options):
                raise ValueError("Duplicate action identity in state.")
            for action in options:
                offered[(state.fingerprint, action.id)] = action
            possible = []
            for action in options:
                reason = _eligible(state, action, simulate)
                if reason is None:
                    possible.append(action)
                else:
                    reasons.append(reason)
                    attempts.append(
                        Attempt(
                            state=state.fingerprint,
                            action=action.id,
                            kind=action.kind,
                            status=reason,
                        )
                    )
            alternatives = possible.copy()
            if method in (Method.STATIC_CP_SAT, Method.ROLLING_CP_SAT) and (
                depth == 0 or method == Method.ROLLING_CP_SAT
            ):
                if not possible:
                    continue
                # Static alternatives may include explicit action prerequisites, never inferred future facts.
                ids = {a.id for a in possible}
                for action in options:
                    if (
                        _eligible(state, action, simulate) == "ACTION_PREREQUISITE"
                        and set(action.requires_actions) - set(state.applied) <= ids
                    ):
                        possible.append(action)
                        ids.add(action.id)
                outcome = _cp(state, tuple(possible), limits.depth - depth)
                solver_statuses.append(outcome["status"])
                if outcome["status"] not in {"OPTIMAL", "FEASIBLE"}:
                    reasons.append("SOLVER_" + outcome["status"])
                    continue
                fixed = list(outcome["selected"])
            if method in (Method.STATIC_CP_SAT, Method.ROLLING_CP_SAT):
                selected = fixed[0] if fixed else None
                possible = [a for a in possible if a.id == selected]
                if fixed:
                    fixed.pop(0)
            rejected: set[str] = set()
            while possible:
                action = possible.pop(0)
                if evaluated >= limits.evaluations:
                    budget_hit = True
                    break
                evaluated += 1
                child, attempt = transition(state, action, ports, simulate=simulate)
                attempts.append(attempt)
                if child is None:
                    reasons.append(attempt.status)
                    rejected.add(action.id)
                    if method == Method.ROLLING_CP_SAT:
                        retry = tuple(a for a in alternatives if a.id not in rejected)
                        if retry:
                            outcome = _cp(state, retry, limits.depth - depth)
                            solver_statuses.append(outcome["status"])
                            if (
                                outcome["status"] in {"OPTIMAL", "FEASIBLE"}
                                and outcome["selected"]
                            ):
                                possible = [
                                    a for a in retry if a.id == outcome["selected"][0]
                                ]
                    continue
                states[child.fingerprint] = child
                children.append(child)
                meaningful = (
                    method not in (Method.GREEDY, Method.ROLLING_CP_SAT)
                    or objective.score(root, child) - objective.score(root, state)
                    > limits.minimum_gain
                )
                if meaningful and _order(root, objective, child) < _order(
                    root, objective, best
                ):
                    best = child
            if budget_hit:
                break
        if budget_hit:
            stop = "EVALUATION_LIMIT"
            break
        if not children:
            stop = next(
                (r for r in reasons if r.startswith("SOLVER_")),
                _stop(reasons, frontier[0]),
            )
            break
        ranked = sorted(children, key=lambda child: _order(root, objective, child))
        if method in (Method.GREEDY, Method.ROLLING_CP_SAT) and (
            objective.score(root, ranked[0]) - objective.score(root, frontier[0])
            <= limits.minimum_gain
        ):
            stop = "MARGINAL_GAIN"
            break
        width = (
            limits.width
            if method == Method.BEAM
            else len(ranked)
            if method == Method.EXHAUSTIVE
            else 1
        )
        frontier = ranked[:width]
        pruned += len(ranked) - len(frontier)
        if method == Method.GREEDY:
            stop = "SINGLE_STEP"
            break
    # Mark selection on the winning lineage, independent of explored and rolled-back branches.
    winner = best
    selected: set[tuple[str, str]] = set()
    while winner.parent is not None and winner.fingerprint != root.fingerprint:
        selected.add((winner.parent, winner.applied[-1]))
        winner = states[winner.parent]
    checks = {}
    for item in attempts:
        checks[(item.state, item.action)] = item
    provenance = tuple(
        Feedback(
            strategy=a.strategy,
            strategy_version=a.strategy_version,
            operation=a.operation,
            operation_version=a.operation_version,
            eligible=a.eligible and a.recalled,
            recalled=a.recalled,
            selected=key in selected,
            executed=bool(
                (c := checks.get(key))
                and c.verification
                and a.kind == Kind.VERIFIED_REPLAY
            ),
            verified=bool(
                c and c.status == "ACCEPTED" and a.kind == Kind.VERIFIED_REPLAY
            ),
            state_before=key[0],
            state_after=c.next_state if c else None,
            reason=c.status if c else "NOT_SELECTED_BY_SEARCH",
            industry=root.industry,
            platform=root.platform,
            model_version=root.model_version,
            article_type=root.article_type,
            query_type=root.intent,
            valid_from=root.as_of,
            effect_scope="COMBINATION"
            if key in selected and len(selected) > 1
            else "SINGLE"
            if key in selected
            else "NONE",
            provenance=a.kind,
        )
        for key, a in offered.items()
    )
    return Result(
        algorithm=method.value,
        policy_version=objective.version,
        stop=stop,
        initial=root.fingerprint,
        best=best.fingerprint,
        history=tuple(states.values()),
        attempts=tuple(attempts),
        feedback=provenance,
        action_path=best.applied[len(root.applied) :],
        evaluated=evaluated,
        pruned=pruned,
        research_reward=objective.score(root, best),
        solver_statuses=tuple(solver_statuses),
        proof="EXACT_WITHIN_CONFIGURED_HORIZON"
        if method == Method.EXHAUSTIVE and stop != "EVALUATION_LIMIT"
        else "NO_GLOBAL_OPTIMALITY_CLAIM",
    )
