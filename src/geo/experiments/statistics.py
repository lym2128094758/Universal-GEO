"""Small, reproducible inference routines for synthetic experiment units."""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from random import Random
from statistics import mean
from typing import Literal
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


def paired_randomization(
    pairs: Mapping[UUID, tuple[float, float]],
    *,
    seed: int,
    draws: int = 1999,
    alternative: Literal["two-sided", "greater", "less"] = "two-sided",
) -> dict:
    """Sharp-null sign randomization for independent randomized pairs."""
    from itertools import product

    if len(pairs) < 2 or draws < 1:
        raise ValueError("Incomplete randomized pair sample.")
    differences = [pairs[key][1] - pairs[key][0] for key in sorted(pairs)]

    def tail(value: float) -> float:
        if alternative == "two-sided":
            return abs(value)
        return value if alternative == "greater" else -value

    if alternative not in {"two-sided", "greater", "less"}:
        raise ValueError("Unknown test alternative.")
    statistic = tail(sum(differences))
    exact = len(differences) <= 16
    rng = Random(seed)
    assignments = (
        product((-1, 1), repeat=len(differences))
        if exact
        else (rng.choices((-1, 1), k=len(differences)) for _ in range(draws))
    )
    hits = sum(
        tail(sum(x * sign for x, sign in zip(differences, signs, strict=True)))
        >= statistic - 1e-12
        for signs in assignments
    )
    n = 2 ** len(differences) if exact else draws
    return {
        ("p_two_sided" if alternative == "two-sided" else "p_one_sided"): (
            hits / n if exact else (hits + 1) / (n + 1)
        ),
        "exact": exact,
        "assignments": n,
        "independent_pairs": len(differences),
        "seed": seed,
    }


def paired_bernoulli_power(
    *, control: float, treatment: float, pairs: int, trials: int, seed: int
) -> dict:
    """Exact paired binary randomization test under independent Bernoulli sampling."""
    from math import comb, sqrt

    if not (0 <= control <= 1 and 0 <= treatment <= 1 and pairs >= 2 and trials > 0):
        raise ValueError("Invalid simulation design.")
    rng = Random(seed)
    rejected = 0
    for _ in range(trials):
        plus = minus = 0
        for _ in range(pairs):
            delta = int(rng.random() < treatment) - int(rng.random() < control)
            plus += delta == 1
            minus += delta == -1
        discordant = plus + minus
        p = min(
            1.0,
            2
            * sum(comb(discordant, k) for k in range(min(plus, minus) + 1))
            / 2**discordant,
        )
        rejected += p <= 0.05
    probability = rejected / trials
    return {
        "input_control_probability": control,
        "input_treatment_probability": treatment,
        "rejection_rate": probability,
        "mc_standard_error": sqrt(probability * (1 - probability) / trials),
        "trials": trials,
        "paired_units": pairs,
        "seed": seed,
        "alpha": 0.05,
        "assumption": "Independent Bernoulli outcomes within and across simulated randomized pairs",
        "test": "Exact two-sided discordant-pair randomization",
    }


def legacy_threshold_probability(threshold: float) -> float:
    """CDF of 0.75U + 0.25V, for independent uniform U and V."""
    if not 0 <= threshold <= 1:
        raise ValueError("Threshold must be in [0,1].")
    if threshold < 0.25:
        return threshold**2 / 0.375
    if threshold <= 0.75:
        return (threshold - 0.125) / 0.75
    return 1 - (1 - threshold) ** 2 / 0.375
