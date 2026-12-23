"""Frozen extension with brand-free queries and independent ablation groups."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, pstdev

from run_geo_exp002 import dump, isolated, stream

from geo.document_processing.knowledge_chunking import ChunkPolicy, slice_document
from geo.experiments.fact_metrics import Evidence, Reference, evaluate
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.experiments.pilot001 import ranking_summary
from geo.experiments.provenance import digest
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding

EXPERIMENT = "GEO-EXP-002/HARD-002-EXTENSION"
ROOT = Path(__file__).resolve().parents[1] / "configs" / "benchmark"
SOURCE = ROOT / "geo_hard_bench_002_extension.txt"
COMPETITORS = ROOT / "geo_hard_bench_002_synthetic_competitors.jsonl"
LOCK = ROOT / "geo_hard_bench_002_extension.lock.json"
MODEL = "2b34e84df040034d4b9eabb62383a87c18955822"
POLICY = ChunkPolicy(chunk_size=300, chunk_overlap=30, min_chunk_size=80)
PRIMARY_CANDIDATES = (
    "fact_coverage_context_budget",
    "fact_coverage",
    "complete_answer",
)
BANDS = ((0, 299), (300, 799), (800, 1999), (2000, 4999), (5000, 9999), (10000, None))
SECTORS = {
    "EDUC": "教育培训",
    "IND": "工业设备",
    "SaaS": "软件产品",
    "RETAIL": "消费电子",
    "B2B": "企业服务",
    "LOCAL": "本地生活",
}
ARMS = (
    "ORIGINAL",
    "DIRECT_REPEAT",
    "VERBATIM_EXTRACTIVE_SUMMARY",
    "DEDUP_SUMMARY",
    "VERBATIM_CONDITION_TABLE",
    "DIRECT_COMBINATION",
    "DEDUP_COMBINATION",
    "LENGTH_CONTROL",
)


def load_corpus():
    families = {}
    for line in SOURCE.read_text(encoding="utf8").splitlines():
        if line.startswith(":: "):
            sector, group, brand = line[3:].split(maxsplit=2)
            family = families[sector] = {
                "brand": brand,
                "split": group,
                "documents": {},
                "facts": {},
                "queries": {},
            }
        elif line.startswith("@ "):
            relation, id_ = line[2:].split()
            doc = family["documents"][relation] = {"product": id_, "lines": []}
        elif line.startswith("! "):
            needed, query = line[2:].split(maxsplit=1)
            assert brand not in query
            family["queries"][f"{sector}/Q{len(family['queries']) + 1}"] = {
                "text": query,
                "required": [f"{sector}/F{x}" for x in needed],
            }
        else:
            if line.startswith("= "):
                assert relation == "target"
                line = line[2:]
                family["facts"][f"{sector}/F{len(family['facts']) + 1}"] = line
            doc["lines"].append(line)
    for sector, family in families.items():
        for doc in family["documents"].values():
            doc["text"] = "\n".join(doc.pop("lines")).strip()
        assert len(family["facts"]) == 2
        assert all(
            family["documents"]["target"]["text"].count(f) == 1
            for f in family["facts"].values()
        )
        family["related"] = [
            {
                "id": item["article_id"],
                "text": item["article"],
                "source": "GEO-INFRA-001-R1/SYNTHETIC",
            }
            for row in COMPETITORS.read_text(encoding="utf-8-sig").splitlines()
            if (item := json.loads(row))["industry"] == SECTORS[sector]
        ]
    return families


def versions(original, first, second):
    def section(heading, body):
        return f"\n\n## {heading}\n\n{body}"

    summary = section("原文重点", f"- {first}\n- {second}")
    table_head = "| 项目 | 原文条款 |\n| --- | --- |\n"
    table = section("适用条件", f"{table_head}| 基本 | {first} |\n| 限制 | {second} |")
    integrated = section("适用条件与限制", f"{table_head}| 基本 | {first} |") + section(
        "注意事项", f"- {second}"
    )
    # Keep every other character unchanged. Preserve each qualified clause verbatim.
    dedup = original
    for fact in (first, second):
        dedup = dedup.replace(f"\n\n{fact}\n\n", "\n\n", 1)
    prefix, marker, rest = original.partition(f"\n\n{first}\n\n")
    assert marker
    control = prefix + "\n" + ">" + f"{first}\n\n" + rest
    assert len(control) == len(original)
    return dict(
        zip(
            ARMS,
            (
                original,
                original + section("重复原文", original),
                original + summary,
                dedup + summary,
                original + table,
                original + summary + table,
                dedup + integrated,
                control,
            ),
            strict=True,
        )
    )


def arm_inputs(family):
    return versions(family["documents"]["target"]["text"], *family["facts"].values())


def band(text):
    return next(
        f"{low}-{hi if hi is not None else 'infinity'}"
        for low, hi in BANDS
        if len(text) >= low and (hi is None or len(text) <= hi)
    )


def settings():
    return {
        "experiment_id": EXPERIMENT,
        "model": MODEL,
        "chunk_policy": POLICY.version,
        "methods": ["bm25", "bge_m3_pgvector", "rrf"],
        "k": 3,
        "evidence_budget": 120,
        "primary_method": "rrf",
        "selection_rule": (
            "Among the three candidates, select largest development standard deviation across "
            "nonmissing query-arm scores. Ties follow candidate order. Use no holdout results."
        ),
        "primary_candidates": PRIMARY_CANDIDATES,
        "intervention": list(ARMS),
        "label_provenance": "PREAUTHORED_SYNTHETIC_REFERENCE",
        "holdout_inferential_status": "EXPLORATORY_THREE_INDEPENDENT_FAMILIES",
        "simulated_generation": False,
        "formal_strategy_execution": False,
    }


def observe(families, split, provider):
    pools = {}
    texts = set()
    inputs = {}
    for sector, family in families.items():
        if family["split"] != split:
            continue
        fixed = {k: v["text"] for k, v in family["documents"].items() if k != "target"}
        fixed.update({x["id"]: x["text"] for x in family["related"]})
        inputs[sector] = arm_inputs(family)
        for arm, target in inputs[sector].items():
            docs = {"target": target, **fixed}
            paragraphs = {
                f"{doc}/{item.chunk_index}": item
                for doc, body in docs.items()
                for item in slice_document(body, POLICY)
            }
            pools[sector, arm] = docs, paragraphs
            texts.update(docs.values())
            texts.update(c.chunk_text for c in paragraphs.values())
        texts.update(q["text"] for q in family["queries"].values())
    rows = []
    originals = {}
    with isolated() as db:
        index = LocalIndex(db, provider, texts, storage="vector")
        for (sector, arm), (docs, paragraphs) in pools.items():
            family = families[sector]
            chunk_text = {k: c.chunk_text for k, c in paragraphs.items()}
            meta = {}
            for chunk_id, chunk in paragraphs.items():
                role, _ = chunk_id.split("/")
                # Same-source reposts may supply a fact. Other documents cannot inherit it.
                literal = frozenset(
                    k for k, f in family["facts"].items() if f in chunk.chunk_text
                )
                accepted = literal if role in {"target", "repost"} else frozenset()
                meta[chunk_id] = Evidence(
                    chunk_id,
                    chunk.token_count,
                    accepted,
                    frozenset(f"{x}/Q" for x in accepted),
                    literal - accepted,
                )
            for query_id, query in family["queries"].items():
                required = frozenset(query["required"])
                articles = rank(query["text"], docs, index)
                ranks = rank(query["text"], chunk_text, index)
                for method, ordering in ranks.items():
                    hits = [meta[x["key"]] for x in ordering]
                    if arm == "ORIGINAL":
                        original_retrieved = (
                            frozenset().union(*(h.facts for h in hits[:3])) & required
                        )
                    else:
                        original_retrieved = originals[sector, query_id, method]
                    if arm == "ORIGINAL":
                        originals[sector, query_id, method] = original_retrieved
                    facts = evaluate(
                        hits,
                        Reference(
                            required,
                            frozenset(f"{x}/Q" for x in required),
                            original_retrieved,
                        ),
                        k=3,
                        budget=120,
                    )
                    relevant = {
                        key: 1 for key, value in meta.items() if value.facts & required
                    }
                    relevant_articles = {"target": 1}
                    if any(key.startswith("repost/") for key in relevant):
                        relevant_articles["repost"] = 1
                    rows.append(
                        {
                            "experiment_id": EXPERIMENT,
                            "split": split,
                            "family": sector,
                            "query_id": query_id,
                            "arm": arm,
                            "method": method,
                            "article_rank": articles[method],
                            "chunk_rank": ordering,
                            "article_metrics": ranking_summary(
                                [x["key"] for x in articles[method]], relevant_articles
                            ),
                            "chunk_metrics": ranking_summary(
                                [x["key"] for x in ordering], relevant
                            ),
                            "facts": facts,
                            "source_present": all(
                                family["facts"][fid] in docs["target"]
                                for fid in required
                            ),
                            "index_snapshot": index.snapshot,
                            "pool_hash": digest(docs),
                            "evidence_bindings": {
                                h.chunk_id: {
                                    "facts": sorted(h.facts),
                                    "wrong": sorted(h.wrong_entities),
                                }
                                for h in hits
                                if h.facts or h.wrong_entities
                            },
                        }
                    )
    return rows


def primary(development):
    spread = {}
    for name in PRIMARY_CANDIDATES:
        scores = [
            row["facts"]["metrics"][name]["value"]
            for row in development
            if row["method"] == "rrf"
        ]
        spread[name] = pstdev(x for x in scores if x is not None)
    selected = max(spread, key=spread.__getitem__)
    if not spread[selected]:
        raise ValueError("No primary candidate discriminates in development.")
    return selected, spread


def aggregate(rows):
    values = defaultdict(list)
    for row in rows:
        key = row["split"], row["method"], row["arm"]
        values[key].append(row)
    output = []
    for (split, method, arm), group in sorted(values.items()):
        result = {"split": split, "method": method, "arm": arm, "queries": len(group)}
        for metric in (
            *PRIMARY_CANDIDATES,
            "qualifier_coverage",
            "original_retention",
            "evidence_redundancy",
        ):
            scores = [r["facts"]["metrics"][metric]["value"] for r in group]
            observed = [x for x in scores if x is not None]
            result[metric] = {
                "n": len(observed),
                "mean": mean(observed) if observed else None,
            }
        result["article_hit1"] = mean(r["article_metrics"]["hit@1"] for r in group)
        result["chunk_recall3"] = mean(r["chunk_metrics"]["recall@3"] for r in group)
        output.append(result)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    families = load_corpus()
    locked = {
        key: value.replace(" ", "")
        for key, value in json.loads(LOCK.read_text(encoding="utf8")).items()
    }
    assert locked["dataset_hash"] == digest(families)
    params = settings()
    assert locked["design_hash"] == digest(params)
    provider = LocalOnnxEmbedding(args.model, args.tokenizer, provider_version=MODEL)
    develop = observe(families, "DEV", provider)
    metric, spread = primary(develop)
    prereg = {
        **params,
        **locked,
        "primary_metric": metric,
        "development_dispersion": spread,
        "development_rows_hash": digest(develop),
    }
    prereg["preregistration_sha256"] = digest(prereg)
    dump(args.output, "preregistration.json", prereg)
    # Read back the locked primary before performing any held-out encoding or ranking.
    assert (
        json.loads((args.output / "preregistration.json").read_text(encoding="utf8"))[
            "primary_metric"
        ]
        == metric
    )
    held = observe(families, "HOLDOUT", provider)
    for row in develop + held:
        row["preregistration_sha256"] = prereg["preregistration_sha256"]
    stream(args.output, "rankings.jsonl", develop + held)
    dump(args.output, "summary.json", aggregate(develop + held))
    dump(args.output, "corpus.json", families)
    dump(args.output, "versions.json", {k: arm_inputs(v) for k, v in families.items()})
    dump(
        args.output,
        "length_bands.json",
        {
            "target": dict(
                Counter(
                    band(f["documents"]["target"]["text"]) for f in families.values()
                )
            ),
            "long_fixed_competitors": dict(
                Counter(
                    band(r["text"]) for f in families.values() for r in f["related"]
                )
            ),
            "bands": BANDS,
        },
    )


if __name__ == "__main__":
    main()
