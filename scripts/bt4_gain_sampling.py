"""Archived event audit and finite-population sampling of unique model requests."""

import math
import random
from collections import Counter, defaultdict
from statistics import mean, variance

from scripts.bt2_rank_audit import write
from scripts.bt3_gain_stats import (
    delta,
    engine_checks,
    exposure_checks,
    grouped,
    pairs,
    sign,
)


def stage(r):
    # evidence_rr covers the *full* BM25 ordering, not an independent recall cutoff.
    return {
        "family": r["family"],
        "id": r["id"],
        "role": r["role"],
        "request": r["request"],
        "R": None,
        "full_rank_fact": int(r["evidence_rr"] > 0),
        "K": r["packed_target"],
        "S": r["joint"],
        "A": r["correct"],
        "A_independent_use": None,
        "V": int(r["target"] and r["supported"]),
        "strict": r["adopted"],
        "correct_without_joint": int(r["correct"] and not r["joint"]),
        "correct_without_strict": int(r["correct"] and not r["adopted"]),
        "quote_without_use": r["quote_without_use"],
        "other_source_supported": int(r["supported"] and not r["target"]),
        "attribution_error": r["attribution_error"],
        "lost_after_ranking": int(r["evidence_rr"] > 0 and not r["hit"]),
        "competitor_displacement": None,
        "competitors": r["competitors"],
        "condition": r["condition"],
        "fact_density": r["fact_density"],
        "slot": r["evidence_slot"],
        "offset": r["slot_offset"],
    }


def audit(source, data, out):
    stages = [stage(r) for r in data]
    states = Counter(
        "".join("?" if s[k] is None else str(s[k]) for k in ("R", "K", "S", "A", "V"))
        for s in stages
    )
    write(out / "gain-stages.csv", stages)
    write(
        out / "gain-joint.csv",
        [{"state": k, "n": v} for k, v in sorted(states.items())],
    )
    ledger = []
    cases = []
    for a, b in pairs([r for r in data if r["eligible"]]):
        d = delta(a, b, "adopted")
        proxy = delta(a, b, "visible_mean")
        record = {
            "family": b["family"],
            "role": b["role"],
            "original": a["id"],
            "edit": b["id"],
            "operation": b["operation"],
            "strict_delta": d,
            "proxy_delta": proxy,
            "proxy_sign": sign(proxy),
            "same_request": int(a["request"] == b["request"]),
        }
        for kind, r in (("base", a), ("edit", b)):
            record.update(
                {
                    kind + "_" + k: v
                    for k, v in stage(r).items()
                    if k not in ("family", "id", "role")
                }
            )
        ledger.append(record)
        if (
            b["family"] in {"F018", "F043", "F046"}
            and b["operation"] == "E06"
            and not b["role"]
        ):
            cases.append(record)
    write(out / "gain-pairs.csv", ledger)
    write(out / "gain-cases.csv", cases)
    write(out / "gain-engines.csv", engine_checks(source))
    write(out / "gain-exposure.csv", exposure_checks(source))
    changed = [r for r in ledger if r["strict_delta"]]
    return {
        "observations": len(stages),
        "pairs": len(ledger),
        "changed": len(changed),
        "wins": sum(r["strict_delta"] > 0 for r in ledger),
        "losses": sum(r["strict_delta"] < 0 for r in ledger),
        "same": sum(r["strict_delta"] == r["proxy_sign"] for r in changed),
        "opposite": sum(r["strict_delta"] == -r["proxy_sign"] for r in changed),
        "proxy_ties": sum(r["proxy_sign"] == 0 for r in changed),
        "states": dict(states),
        "missing": {k: sum(s[k] is None for s in stages) for k in stages[0]},
    }


def requests(data):
    units = []
    for (key,), g in grouped(data, ("request",)).items():
        if any(
            len({r[k] for r in g}) != 1
            for k in ("adopted", "family", "role", "joint", "correct")
        ):
            raise ValueError("request key has inconsistent family or endpoint")
        first = g[0]
        # If both arms share a request, original takes precedence for stratum assignment only.
        label = first["family"][0] + ("-edit" if all(r["edit"] for r in g) else "-base")
        units.append(
            {
                "request": key,
                "family": first["family"],
                "stratum": label,
                "y": first["adopted"],
                "aliases": len(g),
            }
        )
    return units


def allocate(sizes, sigmas, budget):
    if (
        budget < 2 * len(sizes)
        or budget > sum(sizes.values())
        or min(sizes.values()) < 2
    ):
        raise ValueError("need two or more requests per stratum to estimate variance")
    weights = {h: sizes[h] * sigmas[h] for h in sizes}
    if any(w <= 0 for w in weights.values()):
        raise ValueError("zero inclusion probability")
    counts = {h: 2 for h in sizes}
    for _ in range(budget - sum(counts.values())):
        # Discrete marginal reduction of sum_h(N_h sigma_h)^2 / n_h.
        key = max(
            (h for h in sizes if counts[h] < sizes[h]),
            key=lambda h: weights[h] ** 2 / (counts[h] * (counts[h] + 1)),
        )
        counts[key] += 1
    return counts


def simulate(units, budget, method, reps=400):
    pilot = defaultdict(list)
    frame = defaultdict(list)
    for r in units:
        if int(r["family"][1:]) % 5 == 0:
            pilot[r["stratum"]].append(r["y"])
        else:
            frame["all" if method == "srs" else r["stratum"]].append(r)
    sizes = {h: len(group) for h, group in frame.items()}
    sigmas = {}
    for h in frame:
        if method == "neyman":
            if not pilot[h]:
                raise ValueError("missing pilot stratum")
            p = (sum(pilot[h]) + 1) / (len(pilot[h]) + 2)
            sigmas[h] = math.sqrt(p * (1 - p))
        elif method in ("srs", "proportional"):
            sigmas[h] = 1
        else:
            raise ValueError("unknown sampling design")
    counts = allocate(sizes, sigmas, budget)
    population = sum(sizes.values())
    truth = sum(r["y"] for g in frame.values() for r in g) / population
    estimates = []
    variances = []
    selection = []
    for iteration in range(reps):
        rng = random.Random(4100400 + iteration)
        total = var = 0.0
        for h, group in sorted(frame.items()):
            n = counts[h]
            N = sizes[h]
            pi = n / N
            drawn = rng.sample(group, n)
            ys = [r["y"] for r in drawn]
            total += sum(ys) / pi
            var += N**2 * (1 - pi) * variance(ys) / n
            if not iteration:
                selection.extend(
                    {
                        "method": method,
                        "budget": budget,
                        "request": r["request"],
                        "family": r["family"],
                        "stratum": h,
                        "N": N,
                        "n": n,
                        "pi": pi,
                        "y": r["y"],
                    }
                    for r in drawn
                )
        estimates.append(total / population)
        variances.append(var / population**2)
    return {
        "method": method,
        "budget": budget,
        "reps": reps,
        "pilot": len(units) - population,
        "population": population,
        "truth": truth,
        "first": estimates[0],
        "first_var": variances[0],
        "mean": mean(estimates),
        "bias": mean(estimates) - truth,
        "mse": mean((x - truth) ** 2 for x in estimates),
        "empirical_variance": variance(estimates),
        "estimated_variance": mean(variances),
    }, selection


def sample_cost(data, out):
    units = requests(data)
    results = []
    selection = []
    for n in (40, 80, 160):
        for m in ("srs", "proportional", "neyman"):
            stats, draw = simulate(units, n, m)
            results.append(stats)
            selection.extend(draw)
    write(out / "gain-sampling.csv", results)
    write(out / "gain-draw.csv", selection)
    return {
        "requests": len(units),
        "duplicates": len(data) - len(units),
        "tier3": False,
        "target": "mean strict citation per unique non-pilot request",
        "cost": "historical unique request equivalents, not wall time",
        "seed": 4100400,
    }
