"""Rebuild the Pilot001-A corrections from archived rankings and source versions."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from geo.application.hybrid_retrieval import tokenize
from geo.experiments.fact_metrics import Evidence, Reference, evaluate
from geo.experiments.pilot_retrieval import entries

ARMS = ("G00", "G10", "G01", "G11")


def bootstrap(families):
    """Resample whole families, keeping all arms and paired queries together."""
    values = np.asarray(
        [
            [np.mean([q[arm] for q in questions]) for arm in ARMS]
            for _, questions in sorted(families.items())
        ]
    )
    rng = np.random.default_rng(42)
    indices = rng.integers(len(values), size=(50_000, len(values)))
    means = values[indices].mean(axis=1)
    result = {}
    for name, coefficients in {
        "G11_minus_G00": (-1, 0, 0, 1),
        "interaction": (1, -1, -1, 1),
    }.items():
        result[name] = {
            "estimate": float(values.mean(axis=0) @ coefficients),
            "ci95": (np.quantile(means @ coefficients, [0.025, 0.975])).tolist(),
        }
    return {"replications": len(indices), "seed": 42, "families": len(values), **result}


def rebuild(data, archive):
    families = {item["family"]: item for item in data["families"]}
    queries = {q["query_id"]: q for q in data["queries"]}
    all_entries, _ = entries(data["families"])
    chunks = {str(x.id): x for x in all_entries if x.level == "chunk"}
    records = defaultdict(dict)
    rows = [
        x for x in archive["results"] if x["method"] == "RRF" and x["level"] == "chunk"
    ]
    assert len(rows) == len(queries) * len(ARMS)
    for row in sorted(rows, key=lambda x: (x["query_id"], x["arm"])):
        key, arm = row["query_id"], row["arm"]
        query = queries[key]
        source = query["evidence"]
        family = families[query["target"]]
        fact_id = f"{query['target']}/F{family['protected_facts'].index(source) + 1}"
        qualifier = f"{fact_id}/literal_scope"
        relevant = set(row["relevant"])
        hits = []
        summary_ranks = []
        for item in sorted(row["ranking"], key=lambda x: x["rank"]):
            chunk = chunks[item["item"]]
            binds = chunk.family == query["target"] and source in chunk.body
            if binds and chunk.section.startswith("条款摘要"):
                summary_ranks.append(item["rank"])
            hits.append(
                Evidence(
                    item["item"],
                    len(tokenize(chunk.body)),
                    frozenset({fact_id} if binds else ()),
                    frozenset({qualifier} if binds else ()),
                )
            )
        assert relevant == {h.chunk_id for h in hits if h.facts}, key
        ref = Reference(
            frozenset({fact_id}),
            frozenset({qualifier}),
            frozenset(records[key]["G00"]["covered_ids"])
            if arm != "G00"
            else frozenset({fact_id})
            if any(h.facts for h in hits[:3])
            else frozenset(),
        )
        metrics = evaluate(hits, ref, k=3, budget=120)
        records[key][arm] = {
            "hit1": int(hits[0].chunk_id in relevant),
            "chunk_top3": sum(h.chunk_id in relevant for h in hits[:3]),
            "relevant_chunks": len(relevant),
            "summary_top3": any(r <= 3 for r in summary_ranks),
            "unique_evidence_ids": [f"{fact_id}/source_sentence"]
            if metrics["covered_ids"]
            else [],
            "raw_source_preserved": source in family["versions"][arm]["text"],
            **metrics,
        }
    summary = []
    for arm in ARMS:
        cells = [row[arm] for row in records.values()]
        top, total = (
            sum(x[k] for x in cells) for k in ("chunk_top3", "relevant_chunks")
        )
        summary.append(
            {
                "arm": arm,
                "hit1": sum(x["hit1"] for x in cells) / len(cells),
                "chunk_top3": top,
                "relevant_chunks": total,
                "chunk_recall3": top / total,
                "chunk_top3_histogram": dict(
                    sorted(Counter(x["chunk_top3"] for x in cells).items())
                ),
                "unique_evidence_top3": sum(
                    bool(x["unique_evidence_ids"]) for x in cells
                ),
                "complete_answer_top3": sum(
                    x["metrics"]["complete_answer"]["value"] == 1 for x in cells
                ),
                "qualifier_top3": sum(
                    x["metrics"]["qualifier_coverage"]["value"] == 1 for x in cells
                ),
                "summary_top3": sum(x["summary_top3"] for x in cells),
                "raw_source_preserved": sum(x["raw_source_preserved"] for x in cells),
                "fact_coverage_budget120": sum(
                    x["metrics"]["fact_coverage_context_budget"]["value"] for x in cells
                )
                / len(cells),
            }
        )
    deltas = Counter(x["G11"]["hit1"] - x["G00"]["hit1"] for x in records.values())
    by_family = defaultdict(list)
    for key, row in records.items():
        by_family[queries[key]["target"]].append(
            {arm: x["hit1"] for arm, x in row.items()}
        )
    article = [x for x in archive["results"] if x["level"] == "article"]
    audit = {
        "source_experiment": "GEO-EXP-001/Pilot001-A",
        "article_hit1": [sum(x["metrics"]["Hit@1"] for x in article), len(article)],
        "queries_containing_target_brand": sum(
            families[q["target"]]["brand"] in q["query"] for q in queries.values()
        ),
        "target_brand_count": len({a["brand"] for a in families.values()}),
        "target_brand_found_in_another_source": sum(
            any(
                a["brand"] in b["versions"]["G00"]["text"]
                for b in families.values()
                if a is not b
            )
            for a in families.values()
        ),
        "max_source_characters": max(
            len(x["versions"]["G00"]["text"]) for x in families.values()
        ),
    }
    return {
        "audit": audit,
        "summary": summary,
        "paired_hit1": dict(deltas),
        "bootstrap": bootstrap(by_family),
        "queries": records,
    }


def write_report(report, output):
    output.mkdir(parents=True, exist_ok=True)
    (output / "historical_recalculation.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    columns = (
        "arm",
        "hit1",
        "chunk_top3",
        "relevant_chunks",
        "chunk_recall3",
        "unique_evidence_top3",
        "complete_answer_top3",
        "qualifier_top3",
        "summary_top3",
        "raw_source_preserved",
        "fact_coverage_budget120",
    )
    with (output / "historical_corrected.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(report["summary"])
    lines = [
        "# GEO-EXP-001 数字勘误",
        "",
        "原总报告的 G10 与 G01 切片 Hit@1 写反，历史文件保留。下表从原始排序及相关集自动生成。",
        "",
        "| 实验臂 | 切片 Hit@1 | Top-3 相关切片 | 切片 Recall@3 | 唯一证据命中 | 摘要切片 Top-3 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    lines.extend(
        f"| {r['arm']} | {r['hit1']:.2%} | {r['chunk_top3']}/{r['relevant_chunks']} | "
        f"{r['chunk_recall3']:.2%} | {r['unique_evidence_top3']}/40 | {r['summary_top3']}/40 |"
        for r in report["summary"]
    )
    (output / "历史独立勘误.md").write_text("\n".join(lines) + "\n", encoding="utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data, archive = [
        json.loads((args.prior / name).read_text(encoding="utf-8-sig"))
        for name in ("pilot_dataset.json", "e3_results.json")
    ]
    write_report(rebuild(data, archive), args.output)


if __name__ == "__main__":
    main()
