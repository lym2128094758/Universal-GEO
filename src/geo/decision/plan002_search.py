"""Bounded lookahead over the existing checked transition port."""

from collections.abc import Callable
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count

from geo.decision.shadow_models import Action, ArticleState, Attempt
from geo.decision.shadow_planner import Limits, Ports, parse_state, transition

Score = Callable[[ArticleState], float]


@dataclass(frozen=True)
class Search:
    best: ArticleState
    attempts: tuple[Attempt, ...]
    expanded: int
    exhausted: bool


def explore(
    root: ArticleState,
    ports: Ports,
    score: Score,
    *,
    limits: Limits,
    beam: bool = False,
    simulate: bool = False,
) -> Search:
    """Heuristic best first, or bounded beam. No admissible bound is assumed."""
    sequence = count()
    queue = [(-score(root), next(sequence), 0, root)]
    best, attempts, expanded = root, [], 0
    while queue:
        _, _, depth, state = heappop(queue)
        if depth >= limits.depth:
            continue
        expanded += 1
        offers = ports.offers(state, parse_state(state, state.content))
        children = []
        for action in sorted(offers, key=lambda a: a.id):
            if len(attempts) == limits.evaluations:
                return Search(best, tuple(attempts), expanded, False)
            child, trace = transition(state, action, ports, simulate=simulate)
            attempts.append(trace)
            if child is None:
                continue
            value = score(child)
            if value > score(best):
                best = child
            children.append((-value, next(sequence), depth + 1, child))
        for entry in sorted(children)[: limits.width if beam else None]:
            heappush(queue, entry)
    return Search(best, tuple(attempts), expanded, not beam)


def receding_choice(
    root: ArticleState,
    ports: Ports,
    score: Score,
    *,
    horizon: int,
    evaluations: int,
    simulate: bool = False,
) -> tuple[Action | None, Search]:
    """Return only the first action; caller must refresh inputs after real execution."""
    if horizon not in {2, 3}:
        raise ValueError("Choose a two or three step horizon.")
    search = explore(
        root,
        ports,
        score,
        limits=Limits(depth=horizon, evaluations=evaluations),
        simulate=simulate,
    )
    path = search.best.applied[len(root.applied) :]
    selected = next(
        (
            item
            for item in ports.offers(root, parse_state(root, root.content))
            if path and item.id == path[0]
        ),
        None,
    )
    return selected, search
