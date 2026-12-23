from collections import Counter
from datetime import UTC, datetime
from uuid import UUID

from jsonschema import Draft202012Validator

from geo.benchmark.pilot001 import dataset, identifier
from geo.experiments.assignment import CELLS, Assignment, assign
from geo.experiments.exp_statistics import (
    analysis_populations,
    bh_fdr,
    factorial,
    paired,
)
from geo.experiments.fixed_sources import Candidate, import_fixture, position_plan
from geo.experiments.provenance import EvidenceState, fact_outcome
from geo.experiments.statistics import paired_randomization


def test_assignment_modes_balance_and_schema():
    families = {identifier(str(i)): str(i % 4) for i in range(20)}
    run = identifier("test")
    args = {"seed": 7, "assigned_at": datetime(2026, 12, 23, tzinfo=UTC)}
    for mode, arms in (
        ("paired", ("A", "B")),
        ("blocked", CELLS),
        ("factorial_2x2", CELLS),
        ("multi_arm", ("A", "B", "C")),
        ("within_family", CELLS),
    ):
        results = assign(run, families, arms, mode=mode, **args)
        assert results == assign(
            run, dict(reversed(tuple(families.items()))), arms, mode=mode, **args
        )
        counts = Counter(row.arm_id for row in results if row.arm_id)
        if mode == "paired":
            assert sum(row.hold_reason is not None for row in results) == 4
        else:
            assert set(counts) == set(arms)
            assert max(counts.values()) - min(counts.values()) <= 1
        for row in results:
            Draft202012Validator(Assignment.model_json_schema()).validate(
                row.model_dump(mode="json")
            )
    twenty_one = {identifier(str(i)): "" for i in range(21)}
    rows = assign(run, twenty_one, ("A", "B"), mode="paired", **args)
    assert len(rows) == 21
    assert sum(row.hold_reason is not None for row in rows) == 1
    assert Counter(row.arm_id for row in rows) == {"A": 10, "B": 10, None: 1}


def test_facts_rank_population_and_statistics():
    assert all(row["M12_fixture"]["gate"] for row in dataset()["fidelity"])
    assert not fact_outcome([])["gate"]
    assert (
        fact_outcome([EvidenceState.SUPPORTED, EvidenceState.UNKNOWN])["value"] is None
    )
    assert fact_outcome([EvidenceState.NOT_APPLICABLE])["state"] == "NOT_APPLICABLE"
    assert paired({}, seed=8)["p_value"] is None
    fixed = {UUID(int=i): (0.0, 1.0) for i in range(1, 4)}
    assert paired(fixed, seed=8)["p_value"] == 0.25
    assert (
        paired_randomization(fixed, seed=8, alternative="greater")["p_one_sided"]
        == 0.125
    )
    assert paired_randomization(fixed, seed=8, alternative="less")["p_one_sided"] == 1
    assert paired({k: (1, 1) for k in fixed}, seed=8)["p_value"] == 1
    assert bh_fdr([0.005, 0.02, 0.04, 0.50]) == [0.02, 0.04, 0.05333333333333334, 0.5]
    report = factorial(
        {k: dict(zip(CELLS, [0, 1, 2, 4], strict=True)) for k in fixed}, seed=8
    )
    assert report["contrasts"]["interaction"]["estimate"] == 1
    population = analysis_populations([("OBSERVED", 0), ("NOT_INDEXED", None)])
    assert population["all_assigned_mean"] is None
    assert population["all_assigned_bounds"] == [0, 0.5]


def test_position_and_out_of_range_citation():
    sources = [
        Candidate(
            family_id=f"f{i}",
            version_id=f"v{i}",
            url=f"https://pilot.invalid/{i}",
            body=f"item {i}",
        )
        for i in range(5)
    ]
    rows = position_plan("question", sources, "f0", count=5)
    assert [row["target_position"] for row in rows[:5]] == [1, 5, 4, 3, 2]
    assert {row["target_position"] for row in rows[5:]} == set(range(1, 6))
    assert len({row["pool_hash"] for row in rows}) == 1
    bad = import_fixture("[0] [10]", sources, "f0", sources[0].url)
    assert bad["state"] == "NO_CITATION"
    assert not bad["target_url_cited"]
    assert bad["metrics"]["invalid_source_indices"] == [0, 10]
    good = import_fixture(
        "[source](https://pilot.invalid/0?utm_source=fixture)",
        sources,
        "f0",
        sources[0].url,
    )
    assert good["target_url_cited"] and good["target_family_cited"]
