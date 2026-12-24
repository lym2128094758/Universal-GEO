"""Offline planning tournament with a second implementation of path semantics.

Only forecast snapshots are accepted. Raw observations and future interventions
belong to a separate evaluator. Prediction quality cannot be inferred from
agreement with an exhaustive optimum under the same forecast.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import chain
from time import perf_counter
from typing import Annotated

from pydantic import Field, StrictInt, model_validator

from .adaptive import recommend
from .search import ALGORITHMS, EXACT, Limit, Search, quality
from .state import Contract, Problem, Tag, Tags, Units, World

POLICIES = (*ALGORITHMS, "ADAPTIVE", "HIERARCHICAL", "PARETO", "RISK_SENSITIVE")
Tick = Annotated[StrictInt, Field(ge=0)]


class Forecast(Contract):
    problem: Problem
    as_of: Tick
    estimated_at: dict[Tag, Tick]
    interaction_estimated_at: Tick | None = None
    references: dict[Tag, Tags] = Field(default_factory=dict)
    query_deltas: dict[Tag, dict[Tag, StrictInt]] = Field(default_factory=dict)
    uncertainty: dict[Tag, Units] = Field(default_factory=dict)

    @model_validator(mode="after")
    def known_at_dispatch(self):
        p = self.problem
        ids = {a.id for a in p.actions}
        if self.estimated_at.keys() != ids or any(
            t > self.as_of for t in self.estimated_at.values()
        ):
            raise ValueError("missing or future action forecast")
        if p.synergy and (
            self.interaction_estimated_at is None
            or self.interaction_estimated_at > self.as_of
        ):
            raise ValueError("missing or future interaction forecast")
        if any(t != 0 for t in p.revocations):
            raise ValueError("future revocations must not be disclosed")
        if self.query_deltas:
            if self.query_deltas.keys() != ids:
                raise ValueError("incomplete query forecasts")
            for a in p.actions:
                row = self.query_deltas[a.id]
                if row.keys() != p.queries or sum(row.values()) != a.gain:
                    raise ValueError("query effects do not reconcile")
        if self.uncertainty and self.uncertainty.keys() != ids:
            raise ValueError("incomplete uncertainty")
        return self


def _checkpoint(p):
    active = p.authorized - p.revocations.get(0, frozenset())
    for snap in chain((p,), reversed(p.checkpoints)):
        if snap.used_evidence <= active:
            return snap, active
    raise ValueError("no authorized checkpoint")


def _reference_ok(blocks, refs):
    return all(
        src not in blocks or required <= blocks for src, required in refs.items()
    )


def _recompute(f, path):
    """Deliberately use lists and sets, never World, State, reject or advance."""
    p = f.problem
    snap, auth = _checkpoint(p)
    catalog = {a.id: a for a in p.actions}
    past = list(snap.history)
    blocks = set(snap.blocks)
    tags = set(snap.features)
    versions = {snap.article, *snap.versions}
    if not _reference_ok(blocks, f.references) or len(path) > p.steps:
        return None
    gain = cost = risk = uncertainty = 0
    query = Counter(dict.fromkeys(p.queries, 0)) if f.query_deltas else Counter()
    for k in path:
        if k not in catalog:
            return None
        a = catalog[k]
        cost += a.cost
        risk += a.risk
        if (
            cost + p.spent > p.budget
            or risk > p.risk_budget
            or k in p.failures
            or past.count(k) >= a.limit
            or a.version in versions
            or (p.strategies and (a.strategy or k) not in p.strategies)
            or (a.queries and a.queries.isdisjoint(p.queries))
            or not a.after.issubset(past)
            or not a.requires.issubset(tags)
            or not a.prohibits.isdisjoint(tags)
            or any(group.isdisjoint(tags) for group in a.any_of)
            or not a.excludes.isdisjoint(past)
            or any(j in catalog and k in catalog[j].excludes for j in past)
            or not a.blocks.issubset(blocks)
            or not a.removes.issubset(blocks)
            or not a.adds.isdisjoint(blocks)
            or not a.evidence.issubset(auth)
            or any(p.facts.get(key) not in auth for key in a.facts)
        ):
            return None
        blocks.difference_update(a.removes)
        blocks.update(a.adds)
        if not _reference_ok(blocks, f.references):
            return None
        tags.difference_update(a.invalidates)
        tags.update(a.provides)
        if a.version:
            versions.add(a.version)
        past.append(k)
        gain += a.gain
        query.update(f.query_deltas.get(k, {}))
        uncertainty += f.uncertainty.get(k, 0)
    # Interactions fire once, including negative ones, and never repay history.
    interaction = sum(
        b.gain
        for b in p.synergy
        if b.members.issubset(past) and not b.members.issubset(snap.history)
    )
    return {
        "gain": gain + interaction,
        "risk": risk,
        "cost": cost,
        "query": dict(query) if f.query_deltas else None,
        "interaction": interaction,
        "uncertainty": uncertainty if f.uncertainty else None,
        "checkpoint": snap.article,
    }


def independent_replay(config, path):
    return _recompute(Forecast.model_validate(config), path)


def independent_truth(config, *, max_prefixes=200_000):
    """All feasible prefixes including the empty plan; abort instead of partial truth."""
    f = Forecast.model_validate(config)
    if len(f.problem.actions) > 9 or f.problem.steps > 8:
        raise ValueError("truth is restricted to small instances")
    examined = feasible = 0
    best = None
    stack = [()]
    while stack:
        path = stack.pop()
        examined += 1
        if examined > max_prefixes:
            raise ValueError("truth enumeration budget exhausted")
        result = _recompute(f, path)
        if result is None:
            continue
        feasible += 1
        if best is None or result["gain"] > best["gain"]:
            best = {**result, "operations": list(path)}
        if len(path) < f.problem.steps:
            stack.extend((*path, a.id) for a in f.problem.actions)
    if best is None:
        raise ValueError("invalid starting snapshot")
    return {**best, "examined": examined, "feasible_prefixes": feasible}


def _bound(f):
    # Independent relaxation: sum at most H remaining positive gains and all
    # unfinished positive synergies; drop every constraint except use limits.
    p = f.problem
    snap, _ = _checkpoint(p)
    uses = Counter(snap.history)
    slots = [
        a.gain
        for a in p.actions
        if a.gain > 0
        for _ in range(max(0, a.limit - uses[a.id]))
    ]
    return sum(sorted(slots, reverse=True)[: p.steps]) + sum(
        b.gain for b in p.synergy if b.gain > 0 and not b.members.issubset(snap.history)
    )


class MeteredWorld(World):
    """Count rejected, accepted, rollout and re-applied transitions equally."""

    def __init__(self, f, attempt_limit, deadline):
        super().__init__(f.problem)
        self.forecast = f
        self.attempts = 0
        self.attempt_limit = attempt_limit
        self.deadline = deadline
        if not _reference_ok(self.root.state.blocks, f.references):
            raise ValueError("broken reference at checkpoint")

    def advance(self, n, a):
        if self.attempt_limit is not None and self.attempts >= self.attempt_limit:
            raise Limit("ATTEMPT_LIMIT")
        if perf_counter() >= self.deadline:
            raise Limit("TIME_LIMIT")
        self.attempts += 1
        child = super().advance(n, a)
        if child and not _reference_ok(child.state.blocks, self.forecast.references):
            return None
        return child


def _vector(f, n):
    values = Counter()
    for k in n.path:
        values.update(f.query_deltas.get(k, {}))
    return (
        n.score,
        n.state.left,
        n.state.risk,
        *(values[q] for q in sorted(f.problem.queries)),
    )


def _dominates(a, b):
    return a != b and all(x >= y for x, y in zip(a, b, strict=True))


class StudySearch(Search):
    def __init__(self, w, deadline, seed):
        # Search.visit is a diagnostic, never the cross-policy budget.
        super().__init__(w, 2**62, deadline, seed)
        self.frontier = {}

    def _consider(self, n, algorithm):
        f = self.w.forecast
        if algorithm == "RISK_SENSITIVE":

            def metric(v):
                return v.score - sum(f.uncertainty[k] for k in v.path), quality(v)

            if metric(n) > metric(self.best):
                self.best = n
        elif quality(n) > quality(self.best):
            self.best = n
        if algorithm == "PARETO":
            v = _vector(f, n)
            if v in self.frontier or any(_dominates(old, v) for old in self.frontier):
                return
            self.frontier = {
                old: node
                for old, node in self.frontier.items()
                if not _dominates(v, old)
            }
            self.frontier[v] = n

    def policy(self, algorithm, width):
        if algorithm in ALGORITHMS:
            return self.run(algorithm, width)
        f = self.w.forecast
        self._consider(self.best, algorithm)
        layer = [self.best]
        # One representative per touched section before filling spare beam slots.
        try:
            while layer:
                candidates = {}
                for n in layer:
                    for child in self.children(n, False):
                        self._consider(child, algorithm)
                        old = candidates.get(child.state)
                        if old is None or quality(child) > quality(old):
                            candidates[child.state] = child
                self.check()
                order = sorted(candidates.values(), key=quality, reverse=True)
                if algorithm == "HIERARCHICAL":
                    heads = {}
                    for child in order:
                        a = self.w.actions[child.path[-1]]
                        section = min(
                            (b.split("/", 1)[0] for b in a.blocks), default=""
                        )
                        heads.setdefault(section, child)
                    order = list(dict.fromkeys([*heads.values(), *order]))
                elif algorithm == "RISK_SENSITIVE":
                    order.sort(
                        key=lambda n: n.score - sum(f.uncertainty[k] for k in n.path),
                        reverse=True,
                    )
                elif algorithm == "PARETO":
                    order.sort(
                        key=lambda n: _vector(f, n) in self.frontier, reverse=True
                    )
                layer = order[:width]
            return "POLICY_STOP"
        except Limit as exc:
            return str(exc)


def _credit(f, path):
    """Equal split of a newly completed interaction across its new members.

    This is cooperative-game credit for the realized set, not causal attribution.
    """
    snap, _ = _checkpoint(f.problem)
    seen = set(snap.history)
    final = seen.union(path)
    by_id = {a.id: a for a in f.problem.actions}
    credit = defaultdict(float)
    for k in path:
        credit[by_id[k].strategy or k] += by_id[k].gain
    for b in f.problem.synergy:
        added = b.members - seen
        if added and b.members <= final:
            for k in sorted(added):
                credit[by_id[k].strategy or k] += b.gain / len(added)
    return dict(credit)


def solve(config, algorithm, *, mode="attempts", limit=400, seed=1, width=5):
    """Use a common forecast. Wall budgets include selection and model setup.

    Required independent safety replay and reporting are timed separately.
    Attempts are not CPU time. CP-SAT cannot be assigned a comparable transition
    count, so it appears only in the wall-clock experiment.
    """
    if (
        mode not in {"attempts", "wall_ms"}
        or algorithm not in POLICIES
        or type(limit) is not int
        or not 1 <= limit <= 10**7
        or type(seed) is not int
        or not 0 <= seed < 2**31
        or type(width) is not int
        or not 1 <= width <= 512
    ):
        raise ValueError("invalid planning budget")
    if mode == "attempts" and algorithm == "STATIC_CP_SAT":
        raise ValueError("CP-SAT has no comparable transition-attempt budget")
    f = Forecast.model_validate(config)
    if algorithm == "RISK_SENSITIVE" and f.problem.actions and not f.uncertainty:
        raise ValueError("risk-sensitive planning requires explicit uncertainty")
    if algorithm == "PARETO" and not f.query_deltas:
        raise ValueError("multi-query planning requires query deltas")
    start = perf_counter()
    deadline = start + limit / 1000 if mode == "wall_ms" else float("inf")
    attempts = limit if mode == "attempts" else None
    selected = algorithm
    selection_ms = 0.0
    if algorithm == "ADAPTIVE":
        recommendation = recommend(
            f.problem,
            node_limit=attempts or 10**7,
            time_ms=limit if mode == "wall_ms" else 1000,
        )
        selected = recommendation["algorithm"]
        if selected == "STATIC_CP_SAT" and attempts is not None:
            selected = "BEAM_SEARCH"
        selection_ms = (perf_counter() - start) * 1000
    world = MeteredWorld(f, attempts, deadline)
    solver = StudySearch(world, deadline, seed)
    # MCTS may revisit a fully expanded terminal node without an advance.
    # A secondary visit cap applies identically to all policies in this arm.
    if attempts is not None:
        solver.node_limit = attempts
    reason = solver.policy(selected, width)
    search_ms = (perf_counter() - start) * 1000
    node = solver.best
    checked = _recompute(f, node.path)
    if checked is None or (checked["gain"], checked["cost"], checked["risk"]) != (
        node.score,
        world.root.state.left - node.state.left,
        world.root.state.risk - node.state.risk,
    ):
        raise RuntimeError("independent replay disagreement")
    proven = reason == "EXHAUSTED" and selected in EXACT
    upper = checked["gain"] if proven else _bound(f)
    if checked["gain"] > upper:
        raise RuntimeError("bound below feasible path")
    alternatives = []
    for n in solver.frontier.values():
        result = _recompute(f, n.path)
        if result is None or result["gain"] != n.score:
            raise RuntimeError("invalid frontier member")
        alternatives.append({**result, "operations": list(n.path)})
    return {
        **checked,
        "algorithm": algorithm,
        "selected": selected,
        "mode": mode,
        "limit": limit,
        "seed": seed,
        "operations": list(node.path),
        "source": f.problem.source,
        "objective": "FORECAST_ONLY",
        "strategy_credit": _credit(f, node.path),
        "alternatives": alternatives,
        "attempts": world.attempts,
        "visits": solver.nodes,
        "stop": reason,
        "proven": proven,
        "upper": upper,
        "gap": upper - node.score,
        "selection_ms": selection_ms,
        "search_ms": search_ms,
        "replay_report_ms": (perf_counter() - start) * 1000 - search_ms,
        "overrun_ms": max(0.0, search_ms - limit) if mode == "wall_ms" else None,
        "native_status": solver.native,
        "native_branches": solver.branches,
    }
