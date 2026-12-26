"""Audit six named gain classes and compare six local scoring rules offline."""

import argparse
import json
from difflib import SequenceMatcher
from pathlib import Path
from statistics import fmean

from geo.build_lab.contracts import Arm, Experiment, Family, Query
from geo.build_lab.stages import observe
from geo.build_planning.local_evaluation import (
    BUDGETS,
    LocalEvidence,
    better_checkpoint,
)
from geo.build_planning.metric_registry import registry
from geo.build_verify import verify
from geo.studio.review2 import local_reward
from scripts.probe_reward079 import (
    CLAIM,
    CLAUSE_CASES,
    FILL,
    LONG,
    MOVED,
    PEER,
    PLAIN,
    PLAIN_QUERY,
    QUERY,
    SOURCE,
)

SPLITS = ("fixed", "paragraph", "section")


def audit_candidate(scope, text):
    original = scope.source
    edits = SequenceMatcher(None, original, text, autojunk=False).get_opcodes()
    revised = sum(max(j - i, b - a) for label, i, j, a, b in edits if label != "equal")
    safety = verify(original, text, authorized=scope.approved_sources)
    candidate = scope.compare(text, verdict=safety["status"], edit_characters=revised)
    baseline = scope.compare(original, verdict="PASS")
    old = local_reward(original, text, list(scope.queries))["local_gain"]
    base, current = candidate["base"], candidate["current"]
    deltas = [
        current[key] - base[key]
        for key in candidate["observation_mask"]["paired_dimensions"]
        if key != "repeated_claim_fraction"
    ]
    normalized = fmean(deltas) if deltas else None
    eligible = candidate["score"] is not None
    windows = [
        current["budget_coverage"][budget] - base["budget_coverage"][budget]
        for budget in candidate["observation_mask"]["paired_budgets"]
    ]
    multi = fmean(windows) if windows and eligible else None
    return {
        "legacy": old,
        "normalized": normalized,
        "hard_gate": candidate["score"],
        "gain_per_edited_character": candidate["score"] / max(1, revised)
        if eligible
        else None,
        "multi_budget": multi,
        "multi_objective": [candidate["score"], multi, -revised]
        if eligible and multi is not None
        else None,
        "decision": better_checkpoint(candidate, baseline),
        "verdict": safety["status"],
        "score_status": candidate["status"],
        "findings": sorted({finding["code"] for finding in safety["findings"]}),
        "edit_characters": revised,
        "fixed_scope": candidate["scope_id"],
        "observation_mask": candidate["observation_mask"],
    }


def split_contrasts():
    runs = [
        (
            "short",
            "# 服务\n\n" + PEER + "\n\n" + PLAIN,
            "# 服务\n\n" + PLAIN + "\n\n" + PEER,
        ),
        (
            "long",
            "# 使用\n\n" + PEER + FILL + "\n\n## 馆藏目录\n\n" + PLAIN,
            "# 使用\n\n" + PLAIN + "\n\n" + PEER + FILL,
        ),
    ]
    rows = []
    for name, original, candidate in runs:
        query = Query(
            id="catalog",
            text=PLAIN_QUERY,
            intent="服务",
            gold=(PLAIN,),
            gold_source="synthetic",
        )
        for tokens in BUDGETS:
            arms = tuple(
                Arm(id=f"{cut}-{variant}", split=cut, budget=tokens, width=120, top_k=5)
                for cut in SPLITS
                for variant in ("original", "candidate")
            )
            family = Family(
                id=name,
                industry="公共服务",
                partition="test",
                authorized=True,
                evidence_id="synthetic-plain",
                article=original,
                queries=(query,),
                competitors={
                    "peer": "其他馆的档案仅由值班员核对。公共用品在入口按类摆放。"
                },
                versions={
                    arm.id: candidate for arm in arms if arm.id.endswith("-candidate")
                },
            )
            experiment = Experiment(
                dataset="audit097", environment="E3", families=(family,), arms=arms
            )
            scores = {
                arm.id: observe(experiment, family, query, arm, None)[
                    "evidence_coverage"
                ]
                for arm in arms
            }
            for cut in SPLITS:
                base, after = scores[f"{cut}-original"], scores[f"{cut}-candidate"]
                rows.append(
                    {
                        "length": name,
                        "split": cut,
                        "tokens": tokens,
                        "original": base,
                        "candidate": after,
                        "delta": after - base,
                    }
                )
    return rows


def measure():
    scope = LocalEvidence(SOURCE, [QUERY])
    cases = {name: audit_candidate(scope, text) for name, text in CLAUSE_CASES}
    cases["missing_query"] = audit_candidate(
        LocalEvidence(SOURCE, ["南极物种网络登记"]), SOURCE + "\n\n登记资料留存。"
    )
    cases["reordered_evidence"] = audit_candidate(
        LocalEvidence(LONG, [PLAIN_QUERY]), MOVED
    )
    cases["paired_query_tradeoff"] = audit_candidate(
        LocalEvidence(SOURCE, [QUERY, "南泉馆查阅纸质目录"]), SOURCE.replace(PEER, "")
    )
    cases["authorized_duplicate"] = audit_candidate(
        LocalEvidence(SOURCE, [QUERY], [CLAIM]), SOURCE + "\n\n" + CLAIM
    )
    return {
        "registry": registry(),
        "scope": "SYNTHETIC_OFFLINE",
        "cases": cases,
        "bm25_split_pairs": split_contrasts(),
        "model_answer_gain": None,
        "platform_gain": None,
        "causal_gain": None,
        "business_gain": None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = measure()
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
