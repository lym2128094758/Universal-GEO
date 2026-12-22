"""Deterministic CP-SAT for the frozen relation and budget model."""

from dataclasses import asdict, dataclass
from decimal import ROUND_FLOOR, Decimal
from math import floor
from time import perf_counter

import ortools
from ortools.sat.python import cp_model

SCALE = 10_000
STATUSES = frozenset({"OPTIMAL", "FEASIBLE", "INFEASIBLE", "UNKNOWN", "MODEL_INVALID"})


@dataclass(frozen=True)
class Option:
    strategy_id: str
    utility: float | None
    rank: int
    edit: int
    added: int
    cost: int
    eligible: bool = True


@dataclass(frozen=True)
class Budget:
    steps: int
    edit: int
    added: int
    cost: int


@dataclass(frozen=True)
class Constraints:
    requires: tuple[tuple[str, str], ...] = ()
    precedes: tuple[tuple[str, str], ...] = ()
    excludes: tuple[tuple[str, str], ...] = ()
    interactions: tuple[tuple[str, str, float], ...] = ()
    required: tuple[str, ...] = ()


def integer_utility(value: float) -> int:
    return int(
        (Decimal(str(value)) * SCALE + Decimal("0.5")).to_integral_value(
            rounding=ROUND_FLOOR
        )
    )


def stable_order(
    selected: set[str], rank: dict[str, int], ordering: tuple[tuple[str, str], ...]
) -> list[str]:
    remaining = set(selected)
    result = []
    while remaining:
        ready = remaining - {
            b for a, b in ordering if a in remaining and b in remaining
        }
        if not ready:
            raise ValueError("Ordering cycle.")
        item = min(ready, key=lambda key: (rank[key], key))
        result.append(item)
        remaining.remove(item)
    return result


def _valid(
    options: tuple[Option, ...], constraints: Constraints, budget: Budget
) -> None:
    ids = {o.strategy_id for o in options}
    ranks = {o.strategy_id: o.rank for o in options}
    if len(ids) != len(options) or len(ids) > 20 or "STR_CORE_0018" in ids:
        raise ValueError("Invalid option inventory. NO_OP uses the empty solution.")
    if any(
        type(value) is not int or not 0 <= value <= 10**9
        for value in asdict(budget).values()
    ):
        raise ValueError("Invalid budget.")
    if any(
        not (
            isinstance(o.rank, int)
            and o.rank >= 0
            and (
                o.utility is None
                and not o.eligible
                or o.utility is not None
                and -10 <= o.utility <= 10
            )
        )
        or any(
            type(value) is not int or not 0 <= value <= 10**9
            for value in (o.edit, o.added, o.cost)
        )
        for o in options
    ):
        raise ValueError("Invalid option bounds.")
    edges = (*constraints.requires, *constraints.precedes, *constraints.excludes)
    if any(a == b or a not in ids or b not in ids for a, b in edges):
        raise ValueError("Invalid relation endpoint.")
    if not set(constraints.required) <= ids:
        raise ValueError("Unknown forced option.")
    pairs = [frozenset((a, b)) for a, b, _ in constraints.interactions]
    if len(pairs) != len(set(pairs)) or any(
        a == b or a not in ids or b not in ids or not -10 <= weight <= 10
        for a, b, weight in constraints.interactions
    ):
        raise ValueError("Invalid interaction.")
    stable_order(ids, ranks, constraints.requires + constraints.precedes)


def optimize(
    options: tuple[Option, ...],
    budget: Budget,
    constraints: Constraints,
    *,
    timeout: float = 2.0,
) -> dict:
    started = perf_counter()
    result = {
        "solver_version": ortools.__version__,
        "scale": SCALE,
        "workers": 1,
        "seed": 42,
        "status": "MODEL_INVALID",
        "selected": [],
        "objective": None,
        "best_bound": None,
        "tie_break": "fewest-strategies-then-lexicographic-rank-and-id",
        "timeout_seconds": timeout,
    }
    try:
        _valid(options, constraints, budget)
        if not 0 < timeout <= 30:
            raise ValueError("Invalid solver timeout.")
    except (TypeError, ValueError) as exc:
        return result | {
            "error": str(exc),
            "elapsed_ms": (perf_counter() - started) * 1000,
        }
    model = cp_model.CpModel()
    items = sorted(options, key=lambda o: (o.rank, o.strategy_id))
    bits = {o.strategy_id: model.new_bool_var(o.strategy_id) for o in items}
    for o in items:
        if not o.eligible:
            model.add(bits[o.strategy_id] == 0)
    for a, b in constraints.requires:
        model.add_implication(bits[b], bits[a])
    for a, b in constraints.excludes:
        model.add(bits[a] + bits[b] <= 1)
    for a in constraints.required:
        model.add(bits[a] == 1)
    model.add(sum(bits.values()) <= budget.steps)
    for field in ("edit", "added", "cost"):
        model.add(
            sum(getattr(o, field) * bits[o.strategy_id] for o in items)
            <= getattr(budget, field)
        )
    primary = sum(
        integer_utility(o.utility) * bits[o.strategy_id]
        for o in items
        if o.utility is not None
    )
    for a, b, weight in sorted(constraints.interactions):
        if weight:
            joint = model.new_bool_var(f"joint_{a}_{b}")
            model.add(joint <= bits[a])
            model.add(joint <= bits[b])
            model.add(joint >= bits[a] + bits[b] - 1)
            primary += integer_utility(weight) * joint
    n = len(items)
    base = 2**n
    multiplier = n * base + 1
    secondary = n * base + sum(
        (2 ** (n - i - 1) - base) * bits[o.strategy_id] for i, o in enumerate(items)
    )
    model.maximize(primary * multiplier + secondary)
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 42
    solver.parameters.max_time_in_seconds = timeout
    status = solver.status_name(solver.solve(model))
    result.update(status=status, elapsed_ms=(perf_counter() - started) * 1000)
    if status in {"OPTIMAL", "FEASIBLE"}:
        selected = {key for key, bit in bits.items() if solver.boolean_value(bit)}
        objective = solver.value(primary)
        result.update(
            selected=stable_order(
                selected,
                {o.strategy_id: o.rank for o in items},
                constraints.requires + constraints.precedes,
            ),
            objective=objective,
            best_bound=floor(solver.best_objective_bound / multiplier),
        )
    elif status == "MODEL_INVALID":
        result["error"] = model.validate() or "Solver rejected the integer model."
    return result


def omission_reasons(
    option: Option,
    options: tuple[Option, ...],
    selected: list[str],
    budget: Budget,
    constraints: Constraints,
) -> list[str]:
    chosen = set(selected)
    by_id = {o.strategy_id: o for o in options}
    key = option.strategy_id
    trial = chosen | {key}
    reasons = []
    if not option.eligible:
        reasons.append("NOT_PLANNABLE")
    if any({a, b} <= trial for a, b in constraints.excludes):
        reasons.append("COMBINATION_CONFLICT")
    if any(b in trial and a not in trial for a, b in constraints.requires):
        reasons.append("PREREQUISITE_NOT_SELECTED")
    if len(trial) > budget.steps or any(
        sum(getattr(by_id[item], field) for item in trial) > getattr(budget, field)
        for field in ("edit", "added", "cost")
    ):
        reasons.append("BUDGET_EXCEEDED")
    return reasons or ["LOWER_UTILITY_OR_TIE_BREAK"]
