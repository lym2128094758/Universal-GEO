"""Family-level analysis for isolated experiment outcomes."""

from collections.abc import Mapping, Sequence
from math import isfinite
from random import Random
from statistics import NormalDist, mean, quantiles, stdev
from uuid import UUID

from geo.experiments.assignment import CELLS
from geo.experiments.statistics import paired_difference, paired_randomization


def paired(pairs: Mapping[UUID, tuple[float, float]], *, seed: int) -> dict:
    if any(not isfinite(value) for values in pairs.values() for value in values):
        raise ValueError("Nonfinite observation.")
    if len(pairs) < 2:
        return {"status": "INSUFFICIENT_UNITS", "n": len(pairs), "p_value": None}
    test = paired_randomization(pairs, seed=seed)
    return {
        "status": "ESTIMATED",
        **paired_difference(pairs, seed=seed),
        **test,
        "p_value": test["p_two_sided"],
    }


def bh_fdr(p_values: Sequence[float]) -> list[float]:
    if any(not 0 <= value <= 1 for value in p_values):
        raise ValueError("P-values must be probabilities.")
    result = [0.0] * len(p_values)
    tail = 1.0
    order = sorted(range(len(p_values)), key=p_values.__getitem__)
    for rank, index in reversed(list(enumerate(order, 1))):
        tail = min(tail, p_values[index] * len(order) / rank)
        result[index] = tail
    return result


def factorial(families: Mapping[UUID, Mapping[str, float]], *, seed: int) -> dict:
    """Within-family 2x2 contrasts. Resample complete families, not versions."""
    if any(set(profile) != set(CELLS) for profile in families.values()):
        raise ValueError("Incomplete within-family factorial cell profile.")
    if any(not isfinite(x) for values in families.values() for x in values.values()):
        raise ValueError("Nonfinite factorial observation.")
    if len(families) < 2:
        return {"status": "INSUFFICIENT_UNITS", "n": len(families)}
    contrasts = {"summary": [], "numeric_binding": [], "interaction": []}
    for family_id in sorted(families):
        a, b, c, d = (families[family_id][cell] for cell in CELLS)
        contrasts["summary"].append(((b - a) + (d - c)) / 2)
        contrasts["numeric_binding"].append(((c - a) + (d - b)) / 2)
        contrasts["interaction"].append(d - b - c + a)
    rng = Random(seed)
    samples = [rng.choices(range(len(families)), k=len(families)) for _ in range(1999)]
    result = {}
    for name, values in contrasts.items():
        draws = [mean(values[i] for i in sample) for sample in samples]
        cuts = quantiles(draws, n=40, method="inclusive")
        result[name] = {"estimate": mean(values), "ci_95": [cuts[0], cuts[-1]]}
    return {"status": "ESTIMATED", "families": len(families), "contrasts": result}


def analysis_populations(rows: Sequence[tuple[str, float | None]]) -> dict:
    """Missing arm outcomes make the full-assignment point mean unidentified."""
    labels = ("OBSERVED", "NO_ANSWER", "NOT_INDEXED", "FAILED", "UNKNOWN")
    if any(
        state not in labels
        or (state == "OBSERVED") != (value is not None)
        or (value is not None and not 0 <= value <= 1)
        for state, value in rows
    ):
        raise ValueError("Outcomes must be defined only for observed units.")
    counts = {label: sum(state == label for state, _ in rows) for label in labels}
    values = [value for _, value in rows if value is not None]
    complete = bool(rows) and len(rows) == len(values)
    return {
        "status_counts": counts,
        "all_assigned_mean": mean(values) if complete else None,
        "all_assigned_bounds": (
            [
                sum(values) / len(rows),
                (sum(values) + len(rows) - len(values)) / len(rows),
            ]
            if rows
            else None
        ),
        "observed_subset_mean": mean(values) if values else None,
    }


def mde(paired_sd: float, n: int, *, alpha: float = 0.05, power: float = 0.8) -> float:
    if not (
        isfinite(paired_sd)
        and paired_sd > 0
        and n >= 2
        and 0 < alpha < 1
        and 0 < power < 1
    ):
        raise ValueError("Need positive planning variance and at least two pairs.")
    normal = NormalDist()
    return paired_sd / n**0.5 * (normal.inv_cdf(1 - alpha / 2) + normal.inv_cdf(power))


def simulate_power(
    *,
    seed: int,
    families: int,
    repeats: int,
    base: float,
    lift: float,
    pair_correlation: float,
    within_family: float,
    trials: int = 300,
) -> dict:
    """Bernoulli mixtures introduce repeat and control/treatment dependence."""
    if not (
        families >= 2
        and repeats >= 1
        and trials >= 2
        and 0 <= base <= 1
        and 0 <= base + lift <= 1
        and 0 <= pair_correlation <= 1
        and 0 <= within_family <= 1
    ):
        raise ValueError("Invalid simulation parameters.")
    rng = Random(seed)
    rejected = 0
    keys = [UUID(int=i + 1) for i in range(families)]
    for trial in range(trials):
        values = {}
        for key in keys:
            shared = rng.random()
            ctrl, treated = (
                shared if rng.random() < pair_correlation else rng.random()
                for _ in range(2)
            )
            outcomes = [
                mean(
                    (latent if rng.random() < within_family else rng.random())
                    < threshold
                    for _ in range(repeats)
                )
                for latent, threshold in ((ctrl, base), (treated, base + lift))
            ]
            values[key] = tuple(outcomes)
        rejected += (
            paired_randomization(values, seed=seed + trial, draws=299)["p_two_sided"]
            <= 0.05
        )
    p = rejected / trials
    return {
        "rejection_rate": p,
        "mc_se": stdev([1] * rejected + [0] * (trials - rejected)) / trials**0.5,
    }
