import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest

from geo.experiments.design import Arm, Design, SimObservation, allocate, prereg_hash
from geo.experiments.simulation import simulate
from geo.experiments.statistics import (
    holm,
    paired_difference,
    power_simulation,
    unit_means,
)


def design():
    now = datetime(2026, 12, 23, tzinfo=UTC)
    return Design(
        version="1",
        name="simulated",
        question="difference",
        hypothesis="A equals B",
        primary=("M04",),
        safeguards=("M12",),
        allocation="stratified",
        seed=42,
        arms=(Arm(arm_id="G00", kind="original"), Arm(arm_id="G10", kind="strategy")),
        article_families=tuple(UUID(int=i) for i in range(1, 41)),
        query_families=(UUID(int=1),),
        platforms=("deepseek",),
        starts_at=now,
        ends_at=now + timedelta(days=2),
        minimum_units=10,
        budget_cny=0,
        stopping_rule="safety",
        exclusion_rule="not available",
        analysis="family bootstrap",
    )


def test_registration_and_grouping():
    d = design()
    family = d.article_families[0]
    assert prereg_hash(d) == prereg_hash(
        Design.model_validate_json(d.model_dump_json())
    )
    assert allocate(d, family, "education") == allocate(d, family, "education")
    assert {allocate(d, unit, "education")[0] for unit in d.article_families} == {
        "G00",
        "G10",
    }
    with pytest.raises(ValueError):
        allocate(d, family)
    paired = d.model_copy(update={"allocation": "paired"})
    assert (
        allocate(paired, family, pair=UUID(int=1), side=0)[0]
        != allocate(paired, d.article_families[1], pair=UUID(int=1), side=1)[0]
    )
    fixed = d.model_copy(update={"allocation": "fixed", "arms": d.arms[:1]})
    assert allocate(fixed, family) == ("G00", None)
    four = d.model_dump() | {
        "allocation": "factorial_2x2",
        "arms": [
            Arm(arm_id=f"G{i}{j}", kind="original" if not (i or j) else "strategy")
            for i in range(2)
            for j in range(2)
        ],
    }
    factorial = Design.model_validate(four)
    assert {allocate(factorial, unit)[0] for unit in d.article_families} == {
        "G00",
        "G01",
        "G10",
        "G11",
    }


def test_synthetic_outcomes_and_clustering():
    output = simulate()
    cases = output["scenarios"]
    assert cases["positive"]["inference"]["difference"] > 0
    assert cases["negative"]["inference"]["difference"] < 0
    assert cases["combination_failure"]["inference"]["difference"] < 0
    assert cases["safety_harm"]["safety"]["treatment"] < 1
    missing = cases["missing"]["summary"]
    assert missing["article_families"] == 80 and missing["repeat_observations"] == 400
    assert missing["valid_observations"] < 200 and missing["effective_units"] <= 80
    one = SimObservation.model_validate(cases["positive"]["rows"][0])
    with pytest.raises(ValueError, match="Duplicate"):
        unit_means([one, one])
    with pytest.raises(ValueError, match="Censored"):
        SimObservation.model_validate(one.model_dump() | {"state": "failed"})
    assert (
        paired_difference({UUID(int=1): (0, 1), UUID(int=2): (0.25, 0.75)}, seed=1)[
            "difference"
        ]
        == 0.75
    )
    assert holm([0.01, 0.03, 0.02]) == [0.03, 0.04, 0.04]
    output["power_simulation"] = power_simulation(
        base=0.3, treated=0.6, n_per_arm=20, seed=42, trials=25
    )
    if target := os.getenv("GEO_INFRA_C_OUTPUT"):
        path = Path(target)
        path.mkdir(parents=True, exist_ok=True)
        (path / "scenarios_SIMULATED.json").write_text(
            json.dumps(output, ensure_ascii=False), encoding="utf-8"
        )
