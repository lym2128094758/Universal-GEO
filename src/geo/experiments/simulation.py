"""Synthetic observation demonstrations. No network client is used."""

from datetime import UTC, datetime
from random import Random
from uuid import UUID

from geo.experiments.design import SimObservation
from geo.experiments.statistics import (
    cluster_difference,
    factorial_interaction,
    unit_means,
)

SCENARIOS = {
    "null": (0.4, 0.4, "deepseek", "baseline", 0.0, 0.0),
    "positive": (0.3, 0.7, "deepseek", "baseline", 0.0, 0.0),
    "negative": (0.7, 0.3, "deepseek", "baseline", 0.0, 0.0),
    "single_effective": (0.3, 0.7, "deepseek", "baseline", 0.0, 0.0),
    "combination_failure": (0.3, 0.2, "deepseek", "baseline", 0.0, 0.0),
    "platform_contrast": (0.7, 0.4, "doubao", "baseline", 0.0, 0.0),
    "product_epoch_change": (0.4, 0.5, "deepseek", "changed", 0.0, 0.0),
    "missing": (0.4, 0.5, "deepseek", "baseline", 0.75, 0.0),
    "safety_harm": (0.4, 0.6, "deepseek", "baseline", 0.0, 0.2),
}


def simulate(seed: int = 42) -> dict:
    scenarios = {}
    for name, (a, b, platform, version, missing, harm) in SCENARIOS.items():
        rng = Random(seed)
        rows = []
        for index in range(80):
            arm = "control" if index < 40 else "treatment"
            threshold = a if arm == "control" else b
            unit_signal = rng.random()
            for repeat in range(5):
                gone = rng.random() < missing
                result = unit_signal * 0.75 + rng.random() * 0.25 < threshold
                rows.append(
                    SimObservation(
                        family_id=UUID(int=index + 1),
                        query_family=UUID(int=1),
                        arm_id=arm,
                        platform=platform,
                        surface="consumer_web",
                        product_version=version,
                        repeat_index=repeat,
                        captured_at=datetime(2026, 12, 1, tzinfo=UTC),
                        state="failed" if gone else "observed",
                        web_search=None if gone else True,
                        target_cited=None if gone else result,
                        fact_safe=None
                        if gone
                        else rng.random() >= (harm if arm == "treatment" else 0),
                    )
                )
        stats = unit_means(rows)
        groups = stats.pop("units")
        safety = unit_means(rows, "fact_safe")["arm_means"]
        scenarios[name] = {
            "source": "SIMULATED",
            "summary": stats,
            "safety": safety,
            "inference": cluster_difference(
                groups["control"], groups["treatment"], seed=seed
            ),
            "rows": [row.model_dump(mode="json") for row in rows],
        }
    risk_example = {"G00": 0.3, "G10": 0.7, "G01": 0.65, "G11": 0.2}
    return {
        "seed": seed,
        "scenarios": scenarios,
        "simulated_interaction": {
            "cell_assumptions": risk_example,
            "contrast": factorial_interaction(risk_example),
        },
    }
