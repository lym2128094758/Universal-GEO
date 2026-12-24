"""Bounded shadow planners. All algorithms use the same legal transition and replay."""

import tracemalloc
from dataclasses import dataclass, field
from heapq import heappop, heappush
from itertools import count
from math import log, sqrt
from random import Random
from threading import Lock
from time import perf_counter

from ortools.sat.python import cp_model

from .state import Node, Problem, World

ALGORITHMS = (
    "NO_OP",
    "GREEDY",
    "STATIC_CP_SAT",
    "ROLLING_H1",
    "ROLLING_H2",
    "ROLLING_H3",
    "BEAM_SEARCH",
    "EXHAUSTIVE_SEARCH",
    "MEMOIZED_DP",
    "A_STAR",
    "BRANCH_AND_BOUND",
    "MCTS",
)
EXACT = {"A_STAR", "EXHAUSTIVE_SEARCH", "MEMOIZED_DP", "BRANCH_AND_BOUND"}
_trace_lock = Lock()


def quality(n):
    return n.score, n.state.left, n.state.risk, -len(n.path)


class Limit(Exception):
    pass


class Search:
    def __init__(self, w, node_limit, deadline, seed):
        self.w = w
        self.best = w.root
        self.nodes = 0
        self.node_limit = node_limit
        self.deadline = deadline
        self.seed = seed
        self.native = None
        self.branches = None

    def check(self):
        if self.nodes >= self.node_limit:
            raise Limit("NODE_LIMIT")
        if perf_counter() >= self.deadline:
            raise Limit("TIME_LIMIT")

    def visit(self, n, record=True):
        self.check()
        self.nodes += 1
        if record and quality(n) > quality(self.best):
            self.best = n
        return n

    def children(self, n, record=True):
        if not n.state.steps:
            return
        self.check()
        for a in self.w.actions.values():
            child = self.w.advance(n, a)
            if child:
                yield self.visit(child, record)

    def enumerate(self, n, memo=None, prune=False):
        if memo is not None:
            if memo.get(n.state, float("-inf")) >= n.score:
                return
            memo[n.state] = n.score
        if prune and self.w.optimistic(n) <= self.best.score:
            return
        children = self.children(n)
        if prune:
            children = sorted(children, key=quality, reverse=True)
        for child in children:
            self.enumerate(child, memo, prune)

    def astar(self):
        seq = count()
        queue = [(-self.w.optimistic(self.best), next(seq), self.best)]
        seen = {}
        while queue:
            minus, _, n = heappop(queue)
            if -minus <= self.best.score:
                break
            if seen.get(n.state, float("-inf")) >= n.score:
                continue
            seen[n.state] = n.score
            for child in self.children(n):
                upper = self.w.optimistic(child)
                if upper > self.best.score:
                    heappush(queue, (-upper, next(seq), child))

    def beam(self, width):
        frontier = [self.best]
        while frontier:
            level = {}
            for n in frontier:
                for child in self.children(n):
                    if (
                        child.state not in level
                        or child.score > level[child.state].score
                    ):
                        level[child.state] = child
            frontier = sorted(level.values(), key=quality, reverse=True)[:width]

    def look(self, n, h):
        best = n
        if h:
            for c in self.children(n, False):
                leaf = self.look(c, h - 1)
                if quality(leaf) > quality(best):
                    best = leaf
        return best

    def rolling(self, h):
        n = self.best
        while n.state.steps:
            future = self.look(n, h)
            if future.score <= n.score:
                break
            first = future.path[len(n.path)]
            n = self.w.advance(n, self.w.actions[first])
            if quality(n) > quality(self.best):
                self.best = n

    def greedy(self):
        n = self.best
        while n.state.steps:
            child = max(
                self.children(n, False),
                key=lambda c: (
                    (c.score - n.score) / max(1, n.state.left - c.state.left),
                    quality(c),
                ),
                default=n,
            )
            if child.score <= n.score:
                break
            n = self.best = child

    def mcts(self):
        @dataclass
        class Tree:
            node: Node
            options: list | None = None
            children: list = field(default_factory=list)
            visits: int = 0
            total: float = 0

        rng = Random(self.seed)
        root = Tree(self.best)
        scale = max(1, self.w.optimistic(self.best))
        while True:
            self.check()
            branch = [root]
            while True:
                cur = branch[-1]
                if cur.options is None:
                    cur.options = (
                        list(self.w.actions.values()) if cur.node.state.steps else []
                    )
                    rng.shuffle(cur.options)
                child = None
                while cur.options and not child:
                    child = self.w.advance(cur.node, cur.options.pop())
                if child:
                    leaf = Tree(self.visit(child))
                    cur.children.append(leaf)
                    branch.append(leaf)
                    break
                if not cur.children:
                    if cur is root:
                        return
                    self.visit(cur.node)
                    break

                def ucb(t, current=cur):
                    return t.total / t.visits + sqrt(2 * log(current.visits) / t.visits)

                branch.append(max(cur.children, key=ucb))
            n = branch[-1].node
            score = n.score
            while n.state.steps:
                choices = list(self.w.actions.values())
                rng.shuffle(choices)
                next_node = next(
                    (v for a in choices if (v := self.w.advance(n, a))), None
                )
                if not next_node:
                    break
                n = self.visit(next_node)
                score = max(score, n.score)
            for t in branch:
                t.visits += 1
                t.total += score / scale

    def static(self):
        # Static baseline chooses a single subset feasible at the initial state.
        # Pairwise clobbers are excluded conservatively. Timed revocations and
        # full dynamic feasibility are replayed before exposing any prefix.
        w = self.w
        s = w.root.state
        actions = [a for a in w.actions.values() if not w.reject(s, a)]
        model = cp_model.CpModel()
        x = {a.id: model.new_bool_var(a.id) for a in actions}
        model.add(sum(x.values()) <= s.steps)
        model.add(sum(a.cost * x[a.id] for a in actions) <= s.left)
        model.add(sum(a.risk * x[a.id] for a in actions) <= s.risk)

        def clash(a, b):
            return (
                b.id in w.conflicts[a.id]
                or a.provides & b.prohibits
                or a.invalidates & b.requires
                or any(a.invalidates & g for g in b.any_of)
                or a.removes & (b.blocks | b.removes)
                or a.adds & b.adds
                or a.version
                and a.version == b.version
            )

        for i, a in enumerate(actions):
            self.check()
            for b in actions[:i]:
                if clash(a, b) or clash(b, a):
                    model.add(x[a.id] + x[b.id] <= 1)
        objective = sum(a.gain * x[a.id] for a in actions)
        for i, b in enumerate(w.p.synergy):
            missing = sorted(b.members - s.applied)
            if not missing or not all(k in x for k in missing):
                continue
            y = model.new_bool_var(f"interaction{i}")
            model.add_min_equality(y, [x[k] for k in missing])
            objective += y * b.gain
        model.maximize(objective)
        self.native = "MODEL_INVALID"
        if model.validate():
            return
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = self.seed
        solver.parameters.max_number_of_conflicts = self.node_limit
        self.check()
        solver.parameters.max_time_in_seconds = max(
            0.000001, self.deadline - perf_counter()
        )
        status = solver.solve(model)
        self.native = solver.status_name(status)
        self.branches = solver.num_branches
        if status in (cp_model.FEASIBLE, cp_model.OPTIMAL):
            n = w.root
            for a in actions:
                if solver.value(x[a.id]):
                    child = w.advance(n, a)
                    if child:
                        n = self.visit(child)

    def run(self, algorithm, width):
        try:
            if algorithm == "GREEDY":
                self.greedy()
            elif algorithm == "STATIC_CP_SAT":
                self.static()
            elif algorithm.startswith("ROLLING_H"):
                self.rolling(int(algorithm[-1]))
            elif algorithm == "BEAM_SEARCH":
                self.beam(width)
            elif algorithm == "EXHAUSTIVE_SEARCH":
                self.enumerate(self.best)
            elif algorithm == "MEMOIZED_DP":
                self.enumerate(self.best, {})
            elif algorithm == "A_STAR":
                self.astar()
            elif algorithm == "BRANCH_AND_BOUND":
                self.enumerate(self.best, prune=True)
            elif algorithm == "MCTS":
                self.mcts()
            if self.native in ("UNKNOWN", "MODEL_INVALID", "INFEASIBLE"):
                return "CP_" + self.native
            return "EXHAUSTED" if algorithm in EXACT else "POLICY_STOP"
        except Limit as exc:
            return str(exc)


def plan(
    payload: dict, algorithm="GREEDY", *, node_limit=1000, time_ms=250, seed=1, width=4
):
    """The score is projected integer utility, never a measured platform effect."""
    if (
        algorithm not in ALGORITHMS
        or any(type(v) != int or v < 1 for v in (node_limit, time_ms, width))
        or type(seed) != int
        or not 0 <= seed < 2**31
    ):
        raise ValueError("invalid search policy")
    problem = Problem.model_validate(payload)
    world = World(problem)
    # tracemalloc is process global. Never stop or reset someone else's trace.
    with _trace_lock:
        own = not tracemalloc.is_tracing()
        if own:
            tracemalloc.start()
        try:
            start = perf_counter()
            solver = Search(world, node_limit, start + time_ms / 1000, seed)
            reason = solver.run(algorithm, width)
            elapsed = (perf_counter() - start) * 1000
            peak = tracemalloc.get_traced_memory()[1] if own else None
        finally:
            if own:
                tracemalloc.stop()
    n = solver.best
    if world.replay(n.path) != n:
        raise RuntimeError("failed independent path replay")
    proof = reason == "EXHAUSTED" and algorithm in EXACT
    bound = n.score if proof else world.optimistic(world.root)
    fallback = []
    if world.recovered:
        fallback.append("CHECKPOINT:" + world.checkpoint)
    if reason not in ("EXHAUSTED", "POLICY_STOP"):
        fallback.append("BEST_VERIFIED_PREFIX" if n.path else "NO_OP")
    return {
        "algorithm": algorithm,
        "source": problem.source,
        "strategies": list(
            dict.fromkeys(world.actions[k].strategy or k for k in n.path)
        )
        or ["STR_CORE_0018"],
        "operations": list(n.path),
        "gain": n.score,
        "cost": world.root.state.left - n.state.left,
        "spent": problem.budget - n.state.left,
        "risk": problem.risk_budget - n.state.risk,
        "feasible": True,
        "status": "OPTIMAL" if proof else "FEASIBLE",
        "nodes": solver.nodes,
        "elapsed_ms": round(elapsed, 4),
        "peak_bytes": peak,
        "stop_reason": reason,
        "fallback": fallback,
        "optimal": proof,
        "bound": bound,
        "gap": bound - n.score,
        "excluded": {
            a.id: r
            for a in world.actions.values()
            if (r := world.reject(world.root.state, a))
        },
        "trace": world.explain(n.path),
        "cp_status": solver.native,
        "cp_branches": solver.branches,
        "seed": seed,
    }
