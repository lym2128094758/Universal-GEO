"""Small, reproducible inference routines for synthetic experiment units."""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from random import Random
from statistics import mean
from uuid import UUID

from geo.experiments.design import SimObservation


def unit_means(rows: Iterable[SimObservation], metric: str = "target_cited") -> dict:
    if metric not in {
        "target_cited",
        "page_cited",
        "fact_safe",
        "brand_mentioned",
        "web_search",
    }:
        raise ValueError("Unknown implemented metric.")
    seen, groups, families = set(), defaultdict(list), {}
    profile = None
    repeats = 0
    for row in rows:
        current = (row.platform, row.surface, row.product_version)
        if profile is not None and current != profile:
            raise ValueError(
                "Platform, surface and product epoch must be analyzed separately."
            )
        profile = current
        identity = row.family_id, row.query_family, row.repeat_index
        if identity in seen:
            raise ValueError("Duplicate observation identity.")
        seen.add(identity)
        if families.setdefault(row.family_id, row.arm_id) != row.arm_id:
            raise ValueError("Article family appears in several arms.")
        repeats += 1
        value = getattr(row, metric)
        if value is not None:
            groups[row.family_id].append(int(value))
    units = defaultdict(dict)
    for family, values in groups.items():
        units[families[family]][family] = mean(values)
    return {
        "article_families": len(families),
        "repeat_observations": repeats,
        "effective_units": len(groups),
        "valid_observations": sum(map(len, groups.values())),
        "arm_means": {arm: mean(values.values()) for arm, values in units.items()},
        "units": dict(units),
    }


def _interval(draws: list[float]) -> tuple[float, float]:
    draws.sort()
    return draws[int(len(draws) * 0.025)], draws[
        min(len(draws) - 1, int(len(draws) * 0.975))
    ]


def cluster_difference(
    control: Mapping[UUID, float],
    treated: Mapping[UUID, float],
    *,
    seed: int,
    draws: int = 999,
) -> dict:
    if (
        control.keys() & treated.keys()
        or min(len(control), len(treated)) < 2
        or draws < 40
    ):
        raise ValueError(
            "Independent groups with at least two units each are required."
        )
    a = [control[key] for key in sorted(control)]
    b = [treated[key] for key in sorted(treated)]
    rng = Random(seed)
    replicates = [
        mean(rng.choices(b, k=len(b))) - mean(rng.choices(a, k=len(a)))
        for _ in range(draws)
    ]
    return {
        "difference": mean(b) - mean(a),
        "ci_95": _interval(replicates),
        "n_control": len(a),
        "n_treatment": len(b),
        "draws": draws,
        "seed": seed,
    }


def paired_difference(
    pairs: Mapping[UUID, tuple[float, float]], *, seed: int, draws: int = 999
) -> dict:
    if len(pairs) < 2 or draws < 40:
        raise ValueError("At least two independent intact pairs are required.")
    deltas = [pairs[key][1] - pairs[key][0] for key in sorted(pairs)]
    rng = Random(seed)
    return {
        "difference": mean(deltas),
        "ci_95": _interval(
            [mean(rng.choices(deltas, k=len(deltas))) for _ in range(draws)]
        ),
        "independent_pairs": len(deltas),
        "draws": draws,
        "seed": seed,
    }


def holm(p_values: Sequence[float]) -> list[float]:
    if any(not 0 <= value <= 1 for value in p_values):
        raise ValueError("P-values must be probabilities.")
    latest, corrected = 0.0, [0.0] * len(p_values)
    for rank, index in enumerate(
        sorted(range(len(p_values)), key=p_values.__getitem__)
    ):
        latest = min(1.0, max(latest, (len(p_values) - rank) * p_values[index]))
        corrected[index] = latest
    return corrected


def factorial_interaction(means: Mapping[str, float]) -> float:
    return means["G11"] - means["G01"] - means["G10"] + means["G00"]


def power_simulation(
    *, base: float, treated: float, n_per_arm: int, seed: int, trials: int = 100
) -> dict:
    """Independent Bernoulli-unit power for this exact bootstrap decision heuristic."""
    if min(base, treated) < 0 or max(base, treated) > 1 or n_per_arm < 2 or trials < 1:
        raise ValueError("Invalid power assumptions.")
    rng = Random(seed)
    reject = 0
    for _ in range(trials):
        a = {UUID(int=i + 1): float(rng.random() < base) for i in range(n_per_arm)}
        b = {
            UUID(int=n_per_arm + i + 1): float(rng.random() < treated)
            for i in range(n_per_arm)
        }
        lo, hi = cluster_difference(a, b, seed=rng.randrange(2**32), draws=99)["ci_95"]
        reject += not lo <= 0 <= hi
    return {
        "estimated_power": reject / trials,
        "trials": trials,
        "seed": seed,
        "n_per_arm": n_per_arm,
        "simulation_model": "INDEPENDENT_BERNOULLI_UNIT_PERCENTILE_BOOTSTRAP",
    }
