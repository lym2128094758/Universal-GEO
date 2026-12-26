"""Exploratory monitoring of losses within one platform/intent/strategy epoch."""

from bisect import bisect_right
from collections import Counter
from math import isfinite, log, sqrt
from random import Random
from statistics import NormalDist, fmean, pstdev

THRESHOLDS = {
    "EWMA": 1.15,
    "CUSUM": 6.0,
    "WINDOW": 3.25,
    "CHANGE_POINT": 4.1,
    "PSI": 0.95,
    "KS": 1.75,
    "BAYES": 0.999,
}


def _validate(xs):
    if len(xs) < 20 or not all(type(x) in (int, float) and isfinite(x) for x in xs):
        raise ValueError("At least 20 complete finite losses required per series.")


def psi(reference, current):
    """Quartiles of the fixed reference. Jeffreys pseudo-count avoids log(0)."""
    anchor = sorted(reference)
    if not anchor or not current:
        raise ValueError("Empty distribution")
    bins = sorted({anchor[len(anchor) * i // 4] for i in (1, 2, 3)})

    def shares(xs):
        counts = Counter(bisect_right(bins, x) for x in xs)
        k = len(bins) + 1
        return [(counts[i] + 0.5) / (len(xs) + k * 0.5) for i in range(k)]

    return sum(
        (p - q) * log(p / q)
        for p, q in zip(shares(anchor), shares(current), strict=True)
    )


def ks(reference, current):
    """Two-sample Kolmogorov-Smirnov distance scaled by effective size."""
    a, b = sorted(reference), sorted(current)
    m, n = len(a), len(b)
    if min(m, n) == 0:
        raise ValueError("Empty distribution")
    return sqrt(m * n / (m + n)) * max(
        abs(bisect_right(a, x) / m - bisect_right(b, x) / n) for x in set(a + b)
    )


def monitor(reference, observed):
    _validate(reference)
    _validate(observed)
    center, scale = fmean(reference), pstdev(reference)
    if scale <= 0:
        raise ValueError("Reference has zero variance")
    baseline = [(x - center) / scale for x in reference]
    xs = [(x - center) / scale for x in observed]
    history = {k: [] for k in THRESHOLDS}
    ewma = cusum = 0.0
    for i, z in enumerate(xs, 1):
        window = xs[max(0, i - 20) : i]
        ewma = 0.8 * ewma + 0.2 * z
        cusum = max(0.0, cusum + z - 0.5)
        # Reset accumulated CUSUM after signalling for a fresh monitoring interval.
        history["EWMA"].append(ewma)
        history["CUSUM"].append(cusum)
        if cusum >= THRESHOLDS["CUSUM"]:
            cusum = 0.0
        short = window[-10:]
        history["WINDOW"].append(sum(short) / sqrt(len(short)) if i >= 10 else 0.0)
        # Positive shift at an unknown split, known unit variance after standardization.
        span = baseline[-max(0, 40 - i) :] + xs[:i] if i < 40 else xs[i - 40 : i]
        n = len(span)
        total = sum(span)
        left = best = 0.0
        for j, u in enumerate(span[:-5], 1):
            left += u
            if j >= 5:
                best = max(
                    best,
                    ((total - left) / (n - j) - left / j) * sqrt(j * (n - j) / n),
                )
        history["CHANGE_POINT"].append(best)
        history["PSI"].append(psi(baseline, window) if i >= 20 else 0.0)
        history["KS"].append(ks(baseline, window) if i >= 20 else 0.0)
        # Normal(0,1) prior for standardized mean, Normal(mean,1) likelihood.
        history["BAYES"].append(NormalDist().cdf(sum(window) / sqrt(1 + len(window))))
    result = {}
    for method, series in history.items():
        threshold = THRESHOLDS[method]
        crossed = [i for i, x in enumerate(series) if x >= threshold]
        result[method] = {
            "threshold": threshold,
            "first": crossed[0] if crossed else None,
            "alerts": crossed,
            "peak": max(series),
            "latest": series[-1],
            "recovered": bool(crossed and len(series) - 1 - crossed[-1] >= 10),
        }
    return result


def benchmark(seed=20261224, trials=60):
    if trials < 1:
        raise ValueError("trials")
    rng = Random(seed)
    samples = {d: {k: [] for k in THRESHOLDS} for d in (0, 0.5, 1.0, 2.0)}
    shift_start, shift_end = 20, 60
    for _ in range(trials):
        baseline = [rng.gauss(0, 1) for _ in range(100)]
        noise = [rng.gauss(0, 1) for _ in range(100)]
        for d, rows in samples.items():
            trace = monitor(
                baseline,
                [
                    x + (d if shift_start <= i < shift_end else 0)
                    for i, x in enumerate(noise)
                ],
            )
            for k, r in trace.items():
                # Detector alerts use one-based observations. The injection uses zero-based indices.
                alarms = [
                    i - shift_start - 1
                    for i in r["alerts"]
                    if shift_start < i <= shift_end
                ]
                rows[k].append((alarms[0] if alarms else None, r["recovered"]))
    scores = []
    for d, rows in samples.items():
        for k, r in rows.items():
            delays = [v for v, _ in r if v is not None]
            scores.append(
                {
                    "algorithm": k,
                    "shift_sd": d,
                    "trials": trials,
                    "false_positive_rate": len(delays) / trials if not d else None,
                    "miss_rate": 1 - len(delays) / trials if d else None,
                    "delay_mean": fmean(delays) if d and delays else None,
                    "recovered_given_detection": sum(ok for v, ok in r if v is not None)
                    / len(delays)
                    if d and delays
                    else None,
                }
            )
    return scores
