"""Out-of-sample drift traces with fixed BUILD-001 thresholds."""

import csv
import sys
from itertools import product
from math import pi, sin
from pathlib import Path
from random import Random
from statistics import mean

from geo.build_lifecycle.drift import THRESHOLDS, monitor


def evaluate(out, trials=24):
    out.mkdir(exist_ok=True, parents=True)
    rows = []
    for n, noise, pattern in product(
        (30, 100, 240),
        ("normal", "heavy"),
        ("none", "step", "ramp", "periodic", "short"),
    ):
        for effect in (0,) if pattern == "none" else (0.5, 1, 2):
            stats = {key: [] for key in THRESHOLDS}
            for t in range(trials):
                rng = Random(f"BUILD2_holdout_20261225_{n}_{noise}_{t}")

                def sample(rng=rng, noise=noise):
                    if noise == "normal":
                        return rng.gauss(0, 1)
                    return rng.gauss(0, 4 if rng.random() < 0.04 else 1) / 1.6**0.5

                ref = [sample() for _ in range(n)]
                series = [sample() for _ in range(n + 60)]
                end = 20 + (6 if pattern == "short" else n)
                for i in range(20, end):
                    phase = (i - 19) / n
                    series[i] += effect * (
                        phase
                        if pattern == "ramp"
                        else sin(4 * pi * phase)
                        if pattern == "periodic"
                        else 1
                    )
                for k, res in monitor(ref, series).items():
                    hit = next((j - 20 for j in res["alerts"] if 20 <= j < end), None)
                    recovery = next(
                        (
                            j - end + 1
                            for j in range(end + 9, len(series))
                            if not any(j - 9 <= a <= j for a in res["alerts"])
                        ),
                        None,
                    )
                    stats[k].append((hit, recovery))
            for method, values in stats.items():
                hits = [a for a, _ in values if a is not None]
                recovered = [b for a, b in values if a is not None and b is not None]
                rows.append(
                    {
                        "n": n,
                        "noise": noise,
                        "pattern": pattern,
                        "effect": effect,
                        "method": method,
                        "threshold": THRESHOLDS[method],
                        "trials": trials,
                        "fp": len(hits) / trials if not effect else None,
                        "miss": 1 - len(hits) / trials if effect else None,
                        "delay": mean(hits) if hits and effect else None,
                        "recovery_rate": len(recovered) / len(hits)
                        if hits and effect
                        else None,
                        "recovery_delay": mean(recovered)
                        if recovered and effect
                        else None,
                    }
                )
    with (out / "drift.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(len(rows))


if __name__ == "__main__":
    evaluate(Path(sys.argv[1]) / "07_生命周期及漂移监测")
