"""Versioned relation semantics for validation and stable ordering."""

from collections import defaultdict
from dataclasses import dataclass
from heapq import heappop, heappush
from typing import Literal

from pydantic import BaseModel, ConfigDict

from geo.strategies.predicates import (
    DSLValidationError,
    Signal,
    Truth,
    evaluate,
    field_registry,
    validate_predicates,
)

SYMMETRIC = {"CONFLICTS_WITH", "SOFT_CONFLICT", "SYNERGY"}
ORDERING = {"PRECEDES", "REQUIRES"}


class Relation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    source: str
    target: str
    kind: Literal["CONFLICTS_WITH", "PRECEDES", "REQUIRES", "SOFT_CONFLICT", "SYNERGY"]
    weight: Literal[0] = 0
    condition: dict | None = None


@dataclass(frozen=True)
class Combination:
    order: tuple[str, ...]
    issues: tuple[str, ...]


def _cycle_path(outgoing: dict[str, set[str]], remaining: set[str]) -> tuple[str, ...]:
    path = []
    finished = set()

    def visit(node: str) -> tuple[str, ...]:
        if node in path:
            return (*path[path.index(node) :], node)
        if node in finished:
            return ()
        path.append(node)
        for following in sorted(outgoing[node] & remaining):
            if cycle := visit(following):
                return cycle
        finished.add(path.pop())
        return ()

    for node in sorted(remaining):
        if cycle := visit(node):
            return cycle
    return ()


class StrategyGraph:
    def __init__(self, nodes: dict[str, int], edges: tuple[Relation, ...]):
        self.nodes = nodes.copy()
        self.edges = edges
        fields = field_registry()
        seen = set()
        for edge in edges:
            ends = (edge.source, edge.target)
            if ends[0] == ends[1] or not set(ends) <= nodes.keys():
                raise DSLValidationError("L3", "ERR_GRAPH_ENDPOINT", str(ends))
            identity = (edge.kind, *(sorted(ends) if edge.kind in SYMMETRIC else ends))
            if identity in seen:
                raise DSLValidationError("L3", "ERR_GRAPH_DUPLICATE", str(ends))
            seen.add(identity)
            if edge.condition is not None:
                try:
                    validate_predicates([edge.condition], fields)
                except (KeyError, TypeError, ValueError) as exc:
                    raise DSLValidationError(
                        "L3", "ERR_GRAPH_CONDITION", str(exc)
                    ) from exc
        self._sort(set(nodes), edges)
        for node in nodes:
            required = self.prerequisites(node, {}) | {node}
            for edge in edges:
                if (
                    edge.kind == "CONFLICTS_WITH"
                    and edge.condition is None
                    and {edge.source, edge.target} <= required
                ):
                    raise DSLValidationError("L3", "ERR_GRAPH_UNSATISFIABLE", node)

    def _sort(self, selected: set[str], edges: tuple[Relation, ...]) -> tuple[str, ...]:
        outgoing = defaultdict(set)
        indegree = dict.fromkeys(selected, 0)
        for edge in edges:
            u, v = edge.source, edge.target
            if edge.kind in ORDERING and {u, v} <= selected and v not in outgoing[u]:
                outgoing[u].add(v)
                indegree[v] += 1
        queue = []
        for node, count in indegree.items():
            if not count:
                heappush(queue, (self.nodes[node], node))
        order = []
        while queue:
            _, node = heappop(queue)
            order.append(node)
            for dest in outgoing[node]:
                indegree[dest] -= 1
                if indegree[dest] == 0:
                    heappush(queue, (self.nodes[dest], dest))
        if len(order) != len(selected):
            path = _cycle_path(outgoing, selected - set(order))
            raise DSLValidationError("L3", "ERR_GRAPH_CYCLE", " -> ".join(path))
        return tuple(order)

    def _condition(self, edge: Relation, context: dict[str, Signal]) -> Truth:
        return (
            Truth.TRUE
            if edge.condition is None
            else evaluate(edge.condition, context, field_registry(), [])
        )

    def prerequisites(self, node: str, context: dict[str, Signal]) -> set[str]:
        required = set()
        stack = [node]
        while stack:
            target = stack.pop()
            for edge in self.edges:
                if (
                    edge.kind == "REQUIRES"
                    and edge.target == target
                    and edge.source not in required
                    and self._condition(edge, context) == Truth.TRUE
                ):
                    required.add(edge.source)
                    stack.append(edge.source)
        return required

    def combine(
        self, identifiers: list[str], context: dict[str, Signal]
    ) -> Combination:
        selected = set(identifiers)
        if len(identifiers) != len(selected) or not selected <= self.nodes.keys():
            return Combination((), ("DUPLICATE_OR_UNKNOWN_STRATEGY",))
        active = []
        issues = []
        for edge in self.edges:
            pair = {edge.source, edge.target}
            applies = (
                edge.target in selected if edge.kind == "REQUIRES" else pair <= selected
            )
            if not applies:
                continue
            status = self._condition(edge, context)
            key = f"{edge.source}:{edge.target}"
            if status == Truth.UNKNOWN and edge.kind != "SYNERGY":
                issues.append(f"RELATION_CONTEXT_UNKNOWN:{key}")
            if status != Truth.TRUE:
                continue
            active.append(edge)
            if edge.kind in {"CONFLICTS_WITH", "SOFT_CONFLICT"}:
                issues.append(f"{edge.kind}:{key}")
            if edge.kind == "REQUIRES" and edge.source not in selected:
                issues.append(f"MISSING_PREREQUISITE:{key}")
        for node in sorted(selected):
            for needed in sorted(self.prerequisites(node, context) - selected):
                if not any(issue.endswith(f"{needed}:{node}") for issue in issues):
                    issues.append(f"MISSING_TRANSITIVE_PREREQUISITE:{needed}:{node}")
        return Combination(self._sort(selected, tuple(active)), tuple(issues))

    def stable_order(self) -> tuple[str, ...]:
        return self._sort(set(self.nodes), self.edges)
