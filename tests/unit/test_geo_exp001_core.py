import json
from collections import Counter
from datetime import UTC, datetime
from uuid import UUID

from jsonschema import Draft202012Validator

from geo.experiments.assignment import CELLS, Assignment, assign
from geo.experiments.exp_statistics import (
    analysis_populations,
    bh_fdr,
    factorial,
    paired,
)
from geo.experiments.fixed_sources import Candidate, import_fixture, position_plan
from geo.experiments.provenance import EvidenceState, fact_outcome

NOW = datetime(2026, 12, 23, tzinfo=UTC)


def test_allocation_shapes_and_machine_contracts():
    families = {UUID(int=i): "s" for i in range(1, 22)}
    cards = assign(
        UUID(int=90), families, CELLS, mode="factorial_2x2", seed=17, assigned_at=NOW
    )
    assert set(Counter(c.arm_id for c in cards)) == set(CELLS)
    assert sorted(Counter(c.arm_id for c in cards).values()) == [5, 5, 5, 6]
    assert len({c.family_id for c in cards}) == 21
    two = assign(
        UUID(int=90), families, ("A", "B"), mode="paired", seed=17, assigned_at=NOW
    )
    assert len(two) == 21 and sum(c.hold_reason is not None for c in two) == 1
    validator = Draft202012Validator(Assignment.model_json_schema())
    for c in (*cards, *two):
        body = json.loads(c.model_dump_json())
        validator.validate(body)
        assert Assignment.model_validate(body) == c
    for design in ("blocked", "multi_arm"):
        cards = assign(
            UUID(int=90),
            families,
            ("A", "B", "C"),
            mode=design,
            seed=1,
            assigned_at=NOW,
        )
        assert dict(Counter(c.arm_id for c in cards)) == dict.fromkeys(
            ("A", "B", "C"), 7
        )
    within = assign(
        UUID(int=90), families, CELLS, mode="within_family", seed=42, assigned_at=NOW
    )
    assert len(within) == 84 and all(c.exploration_prob is None for c in within)


def test_provenance_and_fixed_source_missingness_are_independent():
    src = [
        Candidate(
            family_id=str(i),
            version_id=str(i),
            url=f"https://example.invalid/{i}",
            body=f"fixture {i}",
        )
        for i in range(1, 6)
    ]
    plan = position_plan("怎样校验数值？", src, "1", count=5)
    assert Counter(r["target_position"] for r in plan) == dict.fromkeys(range(1, 6), 2)
    assert (
        len({r["pool_hash"] for r in plan}) == 1
        and len({r["prompt_hash"] for r in plan}) == 10
    )
    raw = import_fixture(
        "合成示例[0][6][1]。", src, "1", "https://example.invalid/1?utm_source=test"
    )
    assert raw["target_url_cited"] and raw["target_family_cited"]
    assert set(raw["metrics"]["invalid_source_indices"]) == {0, 6}
    assert import_fixture("无引用", src, "1", src[0].url)["state"] == "NO_CITATION"
    assert import_fixture(None, src, "1", src[0].url)["state"] == "NO_ANSWER"
    for sample, state in [
        ((), "UNKNOWN"),
        ((EvidenceState.NOT_RUN,), "NOT_RUN"),
        ((EvidenceState.NOT_APPLICABLE,), "NOT_APPLICABLE"),
    ]:
        row = fact_outcome(sample)
        assert (row["state"], row["value"], row["gate"]) == (state, None, False)


def test_degenerate_inference_and_selection_bias():
    ones = {UUID(int=i): (0, 1) for i in range(1, 4)}
    equal = {key: (1, 1) for key in ones}
    assert paired(ones, seed=42)["p_value"] == 0.25
    assert paired(equal, seed=42)["p_value"] == 1
    assert paired({}, seed=42)["p_value"] is None
    result = analysis_populations(
        [("OBSERVED", 0), ("OBSERVED", 1), ("NOT_INDEXED", None), ("FAILED", None)]
    )
    assert result["all_assigned_mean"] is None
    assert result["observed_subset_mean"] == 0.5
    assert result["all_assigned_bounds"] == [0.25, 0.75]
    assert bh_fdr([0.01, 0.04, 0.02]) == [0.03, 0.04, 0.03]
    contrasts = factorial(
        {k: dict(zip(CELLS, (0.0, 0.1, 0.2, 0.6), strict=True)) for k in ones}, seed=23
    )
    assert abs(contrasts["contrasts"]["interaction"]["estimate"] - 0.3) < 1e-8
