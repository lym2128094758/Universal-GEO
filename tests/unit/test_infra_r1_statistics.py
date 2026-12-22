import json
import os
from pathlib import Path
from uuid import UUID

from geo.experiments.statistics import (
    holm,
    legacy_threshold_probability,
    paired_bernoulli_power,
    paired_difference,
    paired_randomization,
)


def test_monte_carlo_and_exact_paired_randomization():
    pairs = {UUID(int=i): (0.0, 1.0) for i in range(1, 9)}
    assert paired_randomization(pairs, seed=42)["p_two_sided"] == 2 / 256
    assert paired_difference(pairs, seed=42)["ci_95"] == (1.0, 1.0)
    assert holm([0.03, 0.01, 0.02]) == [0.04, 0.03, 0.04]
    assert (
        legacy_threshold_probability(0.3) < 0.3
        and legacy_threshold_probability(0.7) > 0.7
    )
    outputs = {}
    for case, probabilities in (
        ("null", (0.4, 0.4)),
        ("positive", (0.3, 0.65)),
        ("negative", (0.65, 0.3)),
    ):
        outputs[case] = [
            paired_bernoulli_power(
                control=probabilities[0],
                treatment=probabilities[1],
                pairs=40,
                seed=seed,
                trials=1000,
            )
            for seed in (21, 42, 89)
        ]
    assert all(0.01 < r["rejection_rate"] < 0.075 for r in outputs["null"])
    assert all(
        r["rejection_rate"] > 0.65 for k in ("positive", "negative") for r in outputs[k]
    )
    if directory := os.getenv("GEO_INFRA_R1_OUTPUT"):
        out = Path(directory) / "08_统计正确性与功效验证"
        out.mkdir(exist_ok=True, parents=True)
        (out / "9000轮功效与I类错误_模拟.json").write_text(
            json.dumps(outputs, indent=2), encoding="utf-8"
        )
