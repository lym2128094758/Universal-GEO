"""Family-level reporting for paired bounded outcomes with explicit fallbacks."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import comb, isfinite
from random import Random
from statistics import fmean, stdev, variance

from geo.experiments.exp_statistics import mde
from geo.experiments.statistics import holm, paired_difference, paired_randomization


@dataclass(frozen=True, slots=True)
class Pair:
    family: str
    question: str
    control: float | None
    assigned: float | None
    candidate: float | None = None
    outcome: str = "UNCHANGED"
    industry: str | None = None
    length: str | None = None
    intent: str | None = None
    candidate_control: float | None = None

    def __post_init__(self):
        for value in (
            self.control,
            self.assigned,
            self.candidate,
            self.candidate_control,
        ):
            if value is not None and (not isfinite(value) or not 0 <= value <= 1):
                raise ValueError("outcomes must be bounded probabilities")
        if self.outcome not in {"FALLBACK", "UNCHANGED", "VERIFIED_EDIT", "MISSING"}:
            raise ValueError("unknown outcome disposition")
        if self.outcome == "MISSING" and self.assigned is not None:
            raise ValueError("missing assignments cannot carry outcomes")
        if self.outcome in {"FALLBACK", "UNCHANGED"} and self.candidate is not None:
            raise ValueError(
                "original fallback and unmodified views lack a modified candidate"
            )


def family_pairs(rows, field):
    batches = defaultdict(list)
    missing = 0
    for row in rows:
        outcome = getattr(row, field)
        control = row.candidate_control if field == "candidate" else row.control
        if control is None or outcome is None:
            missing += 1
        else:
            batches[row.family].append((control, outcome))
    groups = {
        key: tuple(map(fmean, zip(*members, strict=True)))
        for key, members in batches.items()
    }
    return groups, missing


def sign_test(deltas):
    positive = sum(value > 0 for value in deltas)
    negative = sum(value < 0 for value in deltas)
    discordant = positive + negative
    p = (
        min(
            1.0,
            2
            * sum(comb(discordant, i) for i in range(min(positive, negative) + 1))
            / 2**discordant,
        )
        if discordant
        else None
    )
    return {
        "positive": positive,
        "negative": negative,
        "zero": len(deltas) - discordant,
        "p": p,
    }


def contrast(groups, *, seed, equivalence_margin=None):
    deltas = [b - a for a, b in groups.values()]
    outcome = {
        "families": len(deltas),
        "mean": fmean(deltas) if deltas else None,
        "interval_95": None,
        "p": None,
        "dz": None,
        "sign": sign_test(deltas),
        "equivalence_interval_inside_margin": None,
    }
    if len(deltas) < 2:
        return outcome | {"status": "INSUFFICIENT_FAMILIES"}
    sd = stdev(deltas)
    if not sd:
        return outcome | {"status": "ZERO_VARIANCE"}
    interval = paired_difference(groups, seed=seed, draws=1999)["ci_95"]
    outcome.update(
        status="ESTIMATED",
        interval_95=list(interval),
        p=paired_randomization(groups, seed=seed)["p_two_sided"],
        dz=fmean(deltas) / sd,
    )
    if equivalence_margin is not None:
        outcome["equivalence_interval_inside_margin"] = (
            -equivalence_margin < interval[0] <= interval[1] < equivalence_margin
        )
    return outcome


def report(rows, *, seed, equivalence_margin=None, strata=True):
    """Report assigned and verified candidate populations over identical units."""
    if equivalence_margin is not None and not 0 < equivalence_margin < 1:
        raise ValueError("equivalence margin must be set before analysis")
    rows = tuple(rows)
    if len({(r.family, r.question) for r in rows}) != len(rows):
        raise ValueError("duplicate family/question row")
    populations = {
        "assigned": (rows, "assigned"),
        "verified_edit": (
            tuple(r for r in rows if r.outcome == "VERIFIED_EDIT"),
            "candidate",
        ),
        "headroom": (
            tuple(r for r in rows if r.control is not None and r.control < 1),
            "assigned",
        ),
        "ceiling": (tuple(r for r in rows if r.control == 1), "assigned"),
    }
    result = {
        "query_rows": len(rows),
        "dispositions": dict(Counter(r.outcome for r in rows)),
    }
    for key, (cohort, field) in populations.items():
        pairs, missing = family_pairs(cohort, field)
        result[key] = contrast(
            pairs, seed=seed, equivalence_margin=equivalence_margin
        ) | {
            "query_rows": len(cohort),
            "missing_comparisons": missing,
            "full_cohort_mean_identified": bool(cohort) and missing == 0,
        }
    if strata:
        by_stratum = {}
        for label in ("industry", "length", "intent"):
            groups = defaultdict(list)
            for row in rows:
                groups[getattr(row, label) or "UNOBSERVED"].append(row)
            by_stratum[label] = {
                name: report(group, seed=seed, strata=False)
                for name, group in sorted(groups.items())
            }
        result["strata"] = by_stratum
    return result


def adjusted_pvalues(results):
    """Correct only estimable predeclared primary contrasts."""
    observed = {key: val["p"] for key, val in results.items() if val["p"] is not None}
    return dict(zip(observed, holm(list(observed.values())), strict=True))


@dataclass(frozen=True, slots=True)
class PrePeriod:
    period: str
    family_values: dict[str, float]


def adjust_with_independent_preperiod(dev_outcomes, dev, test_outcomes, test, *, seed):
    """Fit CUPED on separate development families with a shared pre-treatment measure."""
    if (
        not dev.period
        or dev.period != test.period
        or len(dev_outcomes) < 3
        or not test_outcomes
        or dev_outcomes.keys() != dev.family_values.keys()
        or test_outcomes.keys() != test.family_values.keys()
        or (dev_outcomes.keys() & test_outcomes.keys())
    ):
        raise ValueError("complete disjoint development and test families are required")
    x = [dev.family_values[k] for k in dev_outcomes]
    y = [b - a for a, b in dev_outcomes.values()]
    if not all(
        isfinite(v)
        for v in (
            *x,
            *y,
            *test.family_values.values(),
            *(n for pair in test_outcomes.values() for n in pair),
        )
    ):
        raise ValueError("pre-period measurements and outcomes must be finite")
    center = fmean(x)
    xvar = variance(x)
    if not xvar:
        return {"status": "PREPERIOD_ZERO_VARIANCE", "adjusted": None}
    theta = (
        sum((a - center) * b for a, b in zip(x, y, strict=True)) / (len(x) - 1) / xvar
    )
    adjusted = {
        key: (a, b - theta * (test.family_values[key] - center))
        for key, (a, b) in test_outcomes.items()
    }
    return {
        "status": "ESTIMATED",
        "theta_dev": theta,
        "center_dev": center,
        "pre_period_id": dev.period,
        "adjusted": contrast(adjusted, seed=seed),
    }


def planning_power(*, n, upward, downward, paired_sd, seed, trials=2000, alpha=0.05):
    """Simulate a paired sign test with explicit discordance probabilities."""
    if (
        not 0 <= upward <= 1
        or not 0 <= downward <= 1
        or upward + downward > 1
        or trials < 2
        or n < 2
        or not 0 < alpha < 1
    ):
        raise ValueError("invalid family-level power design")
    rng = Random(seed)
    rejected = 0
    for _ in range(trials):
        draws = [rng.random() for _ in range(n)]
        statistic = sign_test(
            [1 if u < upward else -1 if u < upward + downward else 0 for u in draws]
        )
        rejected += statistic["p"] is not None and statistic["p"] <= alpha
    power = rejected / trials
    return {
        "families": n,
        "upward": upward,
        "downward": downward,
        "seed": seed,
        "trials": trials,
        "power": power,
        "mc_standard_error": (power * (1 - power) / trials) ** 0.5,
        "normal_approx_mde": mde(paired_sd, n, alpha=alpha),
    }
