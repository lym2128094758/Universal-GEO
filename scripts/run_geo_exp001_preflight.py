"""Produce portable preflight, E2 fixture, and statistical evidence."""

import argparse
import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from itertools import product
from pathlib import Path
from uuid import UUID

from geo.experiments.assignment import CELLS, Assignment, assign
from geo.experiments.exp_statistics import (
    analysis_populations,
    bh_fdr,
    mde,
    paired,
    simulate_power,
)
from geo.experiments.fixed_sources import Candidate, import_fixture, position_plan
from geo.experiments.provenance import EvidenceState, digest, fact_outcome
from geo.experiments.research_proposals import DeferredCollection, ResearchProposal
from geo.experiments.statistics import holm

NOW = datetime(2026, 12, 23, tzinfo=UTC)


def write(root: Path, name: str, data: object):
    file = root / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(
        json.dumps(data, default=str, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def exact_signed(deltas, alternative):
    if alternative not in {"two-sided", "greater", "less"} or not deltas:
        raise ValueError("Prespecified alternative and paired differences required.")
    statistic = sum(deltas)
    table = {
        "two-sided": lambda trial: abs(trial) >= abs(statistic),
        "greater": lambda trial: trial >= statistic,
        "less": lambda trial: trial <= statistic,
    }
    values = [
        sum(value * sign for value, sign in zip(deltas, signs, strict=True))
        for signs in product((-1, 1), repeat=len(deltas))
    ]
    return sum(table[alternative](value) for value in values) / len(values)


def allocation_result(root):
    exp = UUID(int=100)
    source = {UUID(int=i): "test" for i in range(1, 22)}
    records = {}
    for method, arms in (
        ("paired", ("A", "B")),
        ("blocked", CELLS),
        ("factorial_2x2", CELLS),
        ("multi_arm", ("A", "B", "C")),
        ("within_family", CELLS),
    ):
        cards = assign(exp, source, arms, mode=method, seed=19, assigned_at=NOW)
        parsed = [
            Assignment.model_validate_json(card.model_dump_json()) for card in cards
        ]
        assert (
            list(cards) == parsed
            and {card.family_id for card in cards} == source.keys()
        )
        records[method] = {
            "allocation": dict(Counter(c.arm_id or "HELD" for c in cards)),
            "rows": [card.model_dump(mode="json") for card in cards],
        }
    balanced = assign(
        exp,
        dict(list(source.items())[:20]),
        CELLS,
        mode="factorial_2x2",
        seed=19,
        assigned_at=NOW,
    )
    assert dict(Counter(c.arm_id for c in balanced)) == dict.fromkeys(CELLS, 5)
    records["factorial20"] = dict(Counter(c.arm_id for c in balanced))
    write(root, "05_实验随机分配验证/分配实测.json", records)
    write(
        root,
        "04_实验数据库与契约/Assignment.schema.json",
        Assignment.model_json_schema(),
    )


def e2_result(root):
    candidates = [
        Candidate(
            family_id=f"source-{i}",
            version_id=f"v-{i}",
            url=f"https://pilot.example.invalid/source/{i}",
            body=f"合成资料{i}。仅用于站内条款验证。",
        )
        for i in range(1, 6)
    ]
    orders = position_plan("什么情况下可以提交工单？", candidates, "source-1", count=5)
    answers = [
        "模拟答案[0][6][1]。",
        None,
        "模拟答案没有引文。",
        "模拟答案品牌「合成北湾」[3]。",
    ]
    answer_records = [
        {
            "answer": query,
            "result": import_fixture(
                query, candidates, "source-1", candidates[0].url, ("合成北湾",)
            ),
        }
        for query in answers
    ]
    write(
        root,
        "08_E2来源位置实验/反平衡及答案夹具.json",
        {
            "data_source": "SIMULATED",
            "source_count": 5,
            "orders": orders,
            "answers": answer_records,
            "target_position_counts": dict(
                Counter(r["target_position"] for r in orders)
            ),
            "quote_gain": "NOT_RUN",
            "answer_adoption": "NOT_RUN",
            "recommendation_gain": "NOT_RUN",
        },
    )


def stats_result(root):
    pairs = {UUID(int=i): (0, 1) for i in range(1, 4)}
    zero = paired(pairs, seed=42)
    alternatives = {
        name: exact_signed([1, 1, 1], name) for name in ("two-sided", "greater", "less")
    }
    assert alternatives["two-sided"] == zero["p_value"] == 0.25
    simulations = {}
    for name, base, lift in (
        ("null", 0.30, 0),
        ("rare_null", 0.01, 0),
        ("positive", 0.30, 0.20),
        ("negative", 0.50, -0.20),
    ):
        simulations[name] = simulate_power(
            seed=42,
            families=24,
            repeats=3,
            base=base,
            lift=lift,
            pair_correlation=0.55,
            within_family=0.35,
            trials=350,
        )
    write(
        root,
        "13_统计分析与功效模拟/模拟与边界.json",
        {
            "source": "SIMULATED",
            "trials_per_scenario": 350,
            "assumptions": {
                "families": 24,
                "repeats": 3,
                "mixture_pair_parameter": 0.55,
                "mixture_within_parameter": 0.35,
                "alpha": 0.05,
                "warning": "Mixture parameters are not direct Pearson correlations.",
            },
            "simulation": simulations,
            "zero_variance_nonzero_difference": zero,
            "alternatives": alternatives,
            "all_equal": paired({key: (1, 1) for key in pairs}, seed=42),
            "too_few": paired({}, seed=42),
            "approx_mde": mde(0.25, 40),
            "holm": holm([0.01, 0.04, 0.02]),
            "bh": bh_fdr([0.01, 0.04, 0.02]),
            "missing_not_at_random_example": analysis_populations(
                [
                    ("OBSERVED", 1),
                    ("NOT_INDEXED", None),
                    ("OBSERVED", 1),
                    ("FAILED", None),
                    ("OBSERVED", 0),
                ]
            ),
            "sequential": "NOT_RUN_FIXED_HORIZON_NO_REPEATED_SIGNIFICANCE",
        },
    )
    write(
        root,
        "07_指标注册表及计算验证/M12护栏.json",
        {
            name: fact_outcome(values)
            for name, values in {
                "empty": (),
                "unsupported": (EvidenceState.UNKNOWN,),
                "refutation": (EvidenceState.REFUTED,),
                "verified": (EvidenceState.SUPPORTED,),
                "not_run": (EvidenceState.NOT_RUN,),
                "not_applicable": (EvidenceState.NOT_APPLICABLE,),
            }.items()
        },
    )


def evidence(root):
    hint = ResearchProposal(
        experiment_id=UUID(int=222),
        experiment_hash=digest("synthetic-proposal-contract"),
        strategy_id="STR_CORE_0002",
        strategy_version="1.0.0",
        operation_id="OP_02B",
        operation_version="1.0.0",
        platform="local_offline",
        industry="synthetic",
        query_type="synthetic",
        execution_mode="MANUAL_RESEARCH_PRESENTATION_PROXY",
        sample_size=0,
        environment="E3",
        source="OFFLINE_LOCAL",
        scope="contract example only, no efficacy evidence",
        data_at=NOW,
        expires_at=NOW + timedelta(days=30),
        review_after=NOW + timedelta(days=15),
    )
    write(
        root,
        "15_生命周期证据接口/契约及保留位.json",
        {
            "contract": ResearchProposal.model_json_schema(),
            "illustration": hint.model_dump(mode="json"),
            "external_contract": DeferredCollection.model_json_schema(),
            "future_connectors": [
                DeferredCollection(
                    environment=env,
                    experiment_id=UUID(int=1),
                    tenant_id=UUID(int=2),
                    project_id=UUID(int=3),
                    authorization_reference="example only",
                    platform="no network",
                    surface_type="reserved",
                    preregistration_hash=digest(env),
                ).report()
                for env in ("E4", "E5", "E6")
            ],
        },
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    for export in (allocation_result, e2_result, stats_result, evidence):
        export(args.output)


if __name__ == "__main__":
    main()
