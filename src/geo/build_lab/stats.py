"""Family-weighted paired contrasts. Multiple queries are nested measurements."""

from collections import defaultdict
from math import isfinite
from statistics import mean, median, stdev

from geo.experiments.statistics import (
    holm,
    paired_bernoulli_power,
    paired_difference,
    paired_randomization,
)


def quantile(values, p):
    if not values or not 0 <= p <= 1 or not all(isfinite(v) for v in values):
        raise ValueError("invalid quantile")
    items = sorted(values)
    x = p * (len(items) - 1)
    i = int(x)
    return items[i] + (x - i) * (items[min(i + 1, len(items) - 1)] - items[i])


def describe(xs):
    return (
        {
            "n": len(xs),
            "mean": mean(xs),
            "median": median(xs),
            "q25": quantile(xs, 0.25),
            "q75": quantile(xs, 0.75),
        }
        if xs
        else {"n": 0, "mean": None, "median": None, "q25": None, "q75": None}
    )


def aggregate(rows, *, metric="evidence_coverage", arms=None, seed=42):
    if not rows:
        raise ValueError("empty sample")
    if (
        len({(x["platform"], x.get("product"), x.get("model_version")) for x in rows})
        != 1
    ):
        raise ValueError("analyze each platform/product/model separately")
    groups = defaultdict(dict)
    by_arm = defaultdict(lambda: defaultdict(list))
    for r in rows:
        a = r["arm"]
        value = r[metric]
        if value is not None and (
            type(value) not in (int, float) or not isfinite(value)
        ):
            raise ValueError("nonfinite observation")
        key = (r["family"], r["query_id"])
        if a in groups[key]:
            raise ValueError("duplicate observation")
        groups[key][a] = value
        if value is not None:
            by_arm[a][r["family"]].append(value)
    order = arms or sorted(by_arm.keys() | {r["arm"] for r in rows})
    if (
        not order
        or len(set(order)) != len(order)
        or not {r["arm"] for r in rows} <= set(order)
    ):
        raise ValueError("invalid contrast arms")
    summary = {}
    for a in order:
        units = [mean(group) for group in by_arm[a].values()]
        missing = sum(row.get(a) is None for row in groups.values())
        summary[a] = describe(units) | {
            "missing": missing,
            "assigned_queries": len(groups),
            "complete_mean": mean(units) if not missing else None,
        }
    contrasts = {}
    for a in order[1:]:
        aligned = defaultdict(list)
        for (family, _), group in groups.items():
            if group.get(order[0]) is not None and group.get(a) is not None:
                aligned[family].append((group[order[0]], group[a]))
        pairs = {
            k: (mean(v[0] for v in group), mean(v[1] for v in group))
            for k, group in aligned.items()
        }
        delta = [b - x for x, b in pairs.values()]
        item = describe(delta) | {
            "paired_queries": sum(map(len, aligned.values())),
            "missing_pairs": len(groups) - sum(map(len, aligned.values())),
            "ci_95": None,
            "dz": None,
            "p": None,
        }
        if len(delta) >= 2:
            ci = paired_difference(pairs, seed=seed)
            test = paired_randomization(pairs, seed=seed)
            item.update(
                ci_95=ci["ci_95"],
                dz=mean(delta) / stdev(delta) if stdev(delta) else None,
                p=test["p_two_sided"],
                exact=test["exact"],
            )
        contrasts[a] = item
    tested = [r for r in contrasts.values() if r["p"] is not None]
    for r, adj in zip(tested, holm([r["p"] for r in tested]), strict=True):
        r["holm"] = adj
    return {
        "metric": metric,
        "arms": summary,
        "contrasts": contrasts,
        "control": order[0],
        "inference": "EXPLORATORY_SIGN_SYMMETRY_ONLY",
    }


def strata(rows, key, *, metric="evidence_coverage", arms=None, seed=42):
    if not rows or key not in (
        "industry",
        "platform",
        "intent",
        "length",
        "epoch",
        "gold_source",
    ):
        raise ValueError("invalid strata")
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].append(r)
    out = {
        k: aggregate(group, metric=metric, arms=arms, seed=seed)
        for k, group in groups.items()
    }
    names = set().union(*(set(v["contrasts"]) for v in out.values()))
    spread = {}
    for a in sorted(names):
        estimates = [
            v["contrasts"][a]["mean"]
            for v in out.values()
            if a in v["contrasts"] and v["contrasts"][a]["mean"] is not None
        ]
        spread[a] = max(estimates) - min(estimates) if len(estimates) > 1 else None
    return {"groups": out, "descriptive_range": spread}


def power_curve(control, treatment, sizes, *, seed=42, trials=1000, target=0.8):
    if not sizes or not 0 < target < 1 or any(type(n) != int or n < 2 for n in sizes):
        raise ValueError("invalid power grid")
    runs = [
        paired_bernoulli_power(
            control=control, treatment=treatment, pairs=n, trials=trials, seed=seed + i
        )
        for i, n in enumerate(sorted(set(sizes)))
    ]
    return {
        "curve": runs,
        "first_at_target": next(
            (r["paired_units"] for r in runs if r["rejection_rate"] >= target), None
        ),
        "target": target,
    }
