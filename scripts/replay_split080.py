"""Replay registered paragraph and fixed-width BM25 arms on frozen Pilot-003."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from geo.build_lab.contracts import Arm, Experiment, Family, Query
from geo.build_lab.stages import observe
from geo.build_lab.stats import aggregate, strata
from geo.experiments.provenance import digest
from geo.experiments.statistics import holm
from scripts.geo_model002_r1_corpus import checked_cases
from scripts.geo_model002_r2_corpus import checked, protocol

BUDGETS = (120, 256, 512, 1024, 2048)
PRIMARY = 256
ARMS = ("fixed", "paragraph")
SEED = 84080
PARTITIONS = {"1": "train", "2": "dev", "3": "test", "4": "test"}
PEER_PARTITION = {"train": "development", "dev": "challenge", "test": "natural_holdout"}


def config(cases, peers, budget):
    families = []
    for case in cases:
        partition = PARTITIONS[case["family"][-1]]
        family = Family(
            id=case["family"],
            industry=case["industry"],
            partition=partition,
            authorized=True,
            evidence_id=digest(case["questions"]),
            article=case["source"],
            competitors={
                f"peer-{p['id']}": p["source"][:850]
                for p in peers
                if p["industry"] == case["industry"]
                and p["partition"] == PEER_PARTITION[partition]
            },
            queries=tuple(
                Query(
                    id=q["query_id"],
                    text=q["query_text"],
                    intent=q["intent"],
                    gold=tuple(s["quote"] for s in q["evidence_spans"])
                    if q["answerability"] == "SOURCE"
                    else (),
                    gold_source="rule" if q["answerability"] == "SOURCE" else "missing",
                )
                for q in case["questions"]
            ),
        )
        assert len(family.competitors) == 2
        families.append(family)
    return Experiment(
        dataset="Pilot-003",
        question="固定宽度和自然段切分在固定上下文预算下的必要证据覆盖差异",
        hypothesis="自然段切分在不同长度文章中的证据完整性有差异",
        seed=SEED,
        families=tuple(families),
        arms=tuple(
            Arm(id=split, budget=budget, width=256, top_k=5, split=split)
            for split in ARMS
        ),
    )


def register(cases):
    peers = checked_cases()
    plans = {budget: config(cases, peers, budget) for budget in BUDGETS}
    manifest = {
        "version": "geo-pilot003-split-replay-v1",
        "dataset_sha256": protocol(cases)["data_sha256"],
        "competition_source": "Pilot-002/R1; two 850-character peers per sector and phase",
        "competition_partitions": PEER_PARTITION,
        "analysis": "family_mean_of_complete_query_pairs",
        "primary": {
            "budget": PRIMARY,
            "partition": "test",
            "metric": "evidence_coverage",
        },
        "adjustment": "holm_across_five_budget_contrasts",
        "cluster_interval": "existing paired family bootstrap",
        "partition_status": "HISTORICAL_REPLAY_FAMILY_BOUNDARIES",
        "source_label_status": "PROGRAM_CHECKED_PENDING_INDEPENDENT_REVIEW",
        "study_hashes": {
            budget: digest(x.model_dump(mode="json")) for budget, x in plans.items()
        },
        "allocation": {c["family"]: PARTITIONS[c["family"][-1]] for c in cases},
        "arms": ARMS,
        "seed": SEED,
    }
    return manifest, plans


def measured(plans, cases):
    annotations = {
        q["query_id"]: q["answerability"] for c in cases for q in c["questions"]
    }
    sizes = {
        c["family"]: len(re.findall(r"[\u3400-\u9fff]", c["source"])) for c in cases
    }
    results = {}
    rows = []
    for budget, study in plans.items():
        measurements = [
            observe(study, f, q, a, None)
            | {"answerability": annotations[q.id], "han": sizes[f.id]}
            for f in study.families
            for q in f.queries
            for a in study.arms
        ]
        assert len(measurements) == len(cases) * 5 * len(ARMS)
        assert all(
            (row["evidence_coverage"] is None) == (row["answerability"] != "SOURCE")
            for row in measurements
        )
        grouped = {
            phase: [r for r in measurements if r["partition"] == phase]
            for phase in ("train", "dev", "test")
        }
        results[budget] = {
            phase: aggregate(items, arms=list(ARMS), seed=SEED)
            for phase, items in grouped.items()
        }
        if budget == PRIMARY:
            results[budget]["test_industry"] = strata(
                grouped["test"], "industry", arms=list(ARMS), seed=SEED
            )
        rows.extend(measurements)
    comparisons = [r["test"]["contrasts"]["paragraph"] for r in results.values()]
    tested = [c for c in comparisons if c["p"] is not None]
    for contrast, adjusted in zip(tested, holm([c["p"] for c in tested]), strict=True):
        contrast["holm_across_budgets"] = adjusted
    return {
        "family_counts": Counter(PARTITIONS[c["family"][-1]] for c in cases),
        "industry_counts": Counter(c["industry"] for c in cases),
        "answerability": Counter(annotations.values()),
        "han_range": [min(sizes.values()), max(sizes.values())],
        "over_ten_thousand_han": [k for k, n in sizes.items() if n > 10000],
        "results": results,
        "rows": rows,
        "independent_human_review": None,
        "platform_causal_gain": None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    cases = checked()
    manifest, plans = register(cases)
    with (args.output / "预注册.json").open("x", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, ensure_ascii=False)
    result = measured(plans, cases)
    with (args.output / "六行业逐项配对.json").open("x", encoding="utf-8") as handle:
        json.dump(
            {"preregistration_sha256": digest(manifest)} | result,
            handle,
            indent=2,
            ensure_ascii=False,
        )
    primary = result["results"][PRIMARY]["test"]["contrasts"]["paragraph"]
    print(
        {
            "families": len(cases),
            "rows": len(result["rows"]),
            "primary": primary,
            "long_articles": result["over_ten_thousand_han"],
        }
    )


if __name__ == "__main__":
    main()
