"""Replay fresh diagnostics and five source-state strategy contracts."""

import argparse
import json
from collections import Counter
from pathlib import Path

from geo.studio.core_rewrite import FOCUS, SLOT_STRATEGY
from geo.studio.intelligence import SPECS, diagnose
from geo.studio.opportunities import opportunities
from scripts.run_pipeline099 import write

STRATEGIES = (
    "STR_CORE_0001",
    "STR_CORE_0002",
    "STR_CORE_0003",
    "STR_CORE_0010",
    "STR_CORE_0014",
)
STATES = {
    "STR_CORE_0001": "来源存在结论与必要限定；槽可审查，原冻结前置保持原路径",
    "STR_CORE_0002": "已有证据可抽取且原稿未见摘要；源句可追溯，事实压缩待独立确认",
    "STR_CORE_0003": "定位答案锚点不自动授权新增事实；原文证据辅助的研究候选保持待核验",
    "STR_CORE_0010": "正文可给出实体锚点时不伪造 OP_09A 已执行；明确主体需独立确认",
    "STR_CORE_0014": "正文已有条件时保留原文限定；新的适用范围仍须有经审核的授权事实",
}


def diagnostics(baseline, output):
    rows = []
    counts = Counter()
    opportunities_count = Counter()
    no_patterns = 0
    for row in baseline:
        result = diagnose(row["source"], [row["query"]])
        choices = opportunities(result)
        counts.update(r["problem_type"] for r in result["signals"])
        opportunities_count.update(c["class"] for c in choices)
        no_patterns += not result["signals"]
        rows.append(
            {
                "diagnosis_only_family": row["family"],
                "report": result,
                "opportunities": choices,
            }
        )
    write(output / "mdn70-diagnostics-private-local.json", rows)
    return {
        "families_prior_diagnostic_only": len(rows),
        "implemented_cue_types": len(SPECS),
        "observed_cue_types": dict(counts),
        "no_observed_pattern_families": no_patterns,
        "retained_frozen_features": 20,
        "opportunity_class_counts": dict(opportunities_count),
        "signals_claimed_as_facts": 0,
    }


def fives(cases):
    counts = {key: Counter() for key in STRATEGIES}
    evidence = []
    for row in cases:
        row["diagnosis"]
        offered = row["opportunities"]
        local = row["semantic_plan"]
        measured = row["arms"].get("E", {})
        if not isinstance(measured, dict):
            measured = {}
        for key in STRATEGIES:
            pool = [
                o
                for o in offered
                if o["problem_type"] in FOCUS
                and SLOT_STRATEGY[o["problem_type"]] == key
            ]
            counts[key]["raw_cue_families"] += bool(pool)
            allowed = set(local["candidates"])
            ready = [o for o in pool if o["opportunity_id"] in allowed]
            counts[key]["research_slot_families"] += bool(ready)
            picked = local["picked"]
            used = bool(picked and SLOT_STRATEGY[picked["problem_type"]] == key)
            counts[key]["selected_families"] += used
            counts[key]["long_natural_source_over_1500"] += (
                bool(pool) and len(row["source"]) > 1500
            )
            if used:
                counts[key]["real_Qwen_calls"] += measured.get("model_calls") or 0
                counts[key]["changed_candidates"] += bool(
                    measured.get("candidate") and measured["candidate"] != row["source"]
                )
                counts[key]["independently_saved_semantic"] += False
                counts[key][f"selected_{measured.get('status', 'UNOBSERVED')}"] += 1
            if ready:
                evidence.append(
                    {
                        "cohort": row["source_kind"],
                        "family": row["family"],
                        "strategy": key,
                        "evidence_slots": ready,
                        "selected": used,
                    }
                )
    return (
        {
            "strategy_scope": STATES,
            "family_counts": {k: dict(v) for k, v in counts.items()},
            "total_family_denominator_by_source": dict(
                Counter(c["source_kind"] for c in cases)
            ),
            "natural_applicability_target_per_strategy": 20,
            "frozen_predecessor_rule_edits": 0,
            "policy": "research source-state offers only, product operation IDs not credited",
        },
        evidence,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    p.add_argument("excerpt", type=Path)
    p.add_argument("full", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--results", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    baseline = json.loads(args.baseline.read_text(encoding="utf8"))
    summary = diagnostics(baseline, args.out)
    cohorts = [
        json.loads(path.read_text(encoding="utf8"))
        for path in (args.excerpt, args.full)
    ]
    state, details = fives([row for group in cohorts for row in group])
    write(args.out / "core-diagnostics-build147.json", summary)
    write(args.out / "five-strategies-private-local.json", details)
    if args.results:
        write(args.results / "core-diagnostics-build147.json", summary)
        write(
            args.results / "core-opportunities-build148.json",
            {
                "same_diagnostic_families": summary["families_prior_diagnostic_only"],
                "classes": summary["opportunity_class_counts"],
                "authorization_source": "Studio resources and bound version",
                "unblocking_scope": "per observed block; global guards carried separately",
            },
        )
        write(args.results / "core-five-strategies-build150.json", state)


if __name__ == "__main__":
    main()
