"""Freeze original-only difficulty tags with exact and near-family isolation."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.document_processing.knowledge_chunking import TOKENS
from scripts.freeze_competition140 import OriginalIndex
from scripts.geo_research_runner import store
from scripts.import_real117 import family_groups
from scripts.run_local_patch118 import read_jsonl

BUDGETS = (120, 256, 512, 1024, 2048)


def grouping(docs):
    original = [
        {
            "id": r["family"],
            "source_family": r["family"],
            "title": r["title"],
            "source_domain": r["site"],
            "text": r["research_text"][:16000],
        }
        for r in docs
    ]
    groups, audit = family_groups(original)
    return groups, dict(audit)


def prefix(html_projection, budget):
    iterator = TOKENS.finditer(html_projection)
    for i, mark in enumerate(iterator, 1):
        if i == budget:
            return mark.end()
    return len(html_projection)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("corpus", type=Path)
    p.add_argument("competitors", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    docs = json.loads(
        (args.corpus / "natural-corpus-private-local.json").read_text(encoding="utf8")
    )
    queries = json.loads(
        (args.corpus / "source-backed-queries-private-local.json").read_text(
            encoding="utf8"
        )
    )
    groups, duplicates = grouping(docs)
    by_family = {r["family"]: r for r in docs}
    titles = {r["title"].strip().casefold() for r in docs}
    archived = [
        r
        for r in read_jsonl(args.competitors / "excerpt-competitors.jsonl")
        if r["title"].strip().casefold() not in titles
        and r["evaluation_split"] == "held_out"
    ]
    article_splits = {
        group: "development" if i % 5 < 2 else "held_out"
        for i, group in enumerate(sorted(set(groups.values()), key=fingerprint))
    }
    rankings = {
        split: OriginalIndex(
            [
                {"id": r["family"], "text": r["research_text"]}
                for r in docs
                if article_splits[groups[r["family"]]] == split
            ]
            + archived
        )
        for split in ("development", "held_out")
    }
    traces = []
    difficulty = Counter()
    coverage = defaultdict(Counter)
    for row in queries:
        article = by_family[row["family"]]
        split = article_splits[groups[row["family"]]]
        position = rankings[split].ordering(row["text"])
        i = (position.index(row["family"]) + 1) if row["family"] in position else None
        a, b = row["answer_scope"]
        source = article["research_text"]
        prefix_coverage = {
            str(budget): b <= prefix(source, budget) for budget in BUDGETS
        }
        tags = []
        if i is None or i > 5:
            tags.append("BELOW_ORIGINAL_TOP5")
        if a > len(source) // 2:
            tags.append("EVIDENCE_AFTER_HALF")
        if not prefix_coverage["256"]:
            tags.append("EVIDENCE_OUTSIDE_256_PREFIX")
        difficulty.update(tags)
        coverage[split].update(k for k, v in prefix_coverage.items() if v)
        traces.append(
            row
            | {
                "near_group": groups[row["family"]],
                "split": split,
                "original_target_rank": i,
                "prefix_budget_coverage": prefix_coverage,
                "difficulty": tags,
            }
        )
    out = {
        "natural_article_records": len(docs),
        "source_family_groups": len(set(groups.values())),
        "split_clusters": dict(Counter(article_splits.values())),
        "duplicate_audit": duplicates,
        "question_split": dict(Counter(r["split"] for r in traces)),
        "existing_competitor_excerpts_after_exact_title_exclusion": len(archived),
        "natural_article_competitor_records": len(docs),
        "difficulty_based_on_original": dict(difficulty),
        "prefix_counts_by_budget": dict(coverage),
        "source_derived_probes_not_actual_queries": True,
        "original_rank_source_pool": "same target split plus common frozen archival rivals",
        "cross_dataset_semantic_contamination_unproven": True,
    }
    store(args.out / "original-only-annotations-private-local.json", traces)
    store(args.out / "aggregate.json", out)
    if args.aggregate:
        store(args.aggregate, out)
    print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
