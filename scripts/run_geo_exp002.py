"""Audit the prior exact rankings and run the frozen hard benchmark on local pgvector."""

import argparse
import csv
import json
import os
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path
from statistics import mean
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from geo.application.hybrid_retrieval import TOKENIZER_VERSION
from geo.benchmark.hard_001 import ASSET, build, content_hash, fingerprint
from geo.document_processing.knowledge_chunking import ChunkPolicy, slice_document
from geo.experiments import pilot_retrieval
from geo.experiments.exp_statistics import factorial
from geo.experiments.fact_metrics import Evidence, Reference, evaluate
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.experiments.pilot001 import ranking_summary
from geo.experiments.provenance import digest
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding


def dump(root, name, value):
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(value, ensure_ascii=False, default=str, indent=2) + "\n",
        encoding="utf-8",
    )


def table(root, name, rows):
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def stream(root, name, rows):
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


@contextmanager
def isolated():
    url = make_url(os.environ["GEO_TEST_ADMIN_DATABASE_URL"])
    if url.host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("A disposable local PostgreSQL server is required.")
    name = "geo_exp002_" + uuid4().hex
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as db:
        db.exec_driver_sql("CREATE DATABASE " + name)
    database = create_engine(url.set(database=name))
    try:
        with database.begin() as db:
            db.exec_driver_sql("CREATE EXTENSION vector")
            yield db
    finally:
        database.dispose()
        with admin.connect() as db:
            db.exec_driver_sql("DROP DATABASE " + name)
        admin.dispose()


def paired_report(rows):
    per_family = defaultdict(lambda: defaultdict(list))
    per_query = defaultdict(dict)
    for family, query, arm, val in rows:
        per_family[family][arm].append(val)
        per_query[query][arm] = val
    cells = ("G00", "G10", "G01", "G11")
    eligible = {
        family: {arm: mean(values[arm]) for arm in cells}
        for family, values in per_family.items()
        if set(cells) <= values.keys()
    }
    comparisons = {}
    for arm in cells[1:]:
        pair = [
            (v["G00"], v[arm]) for v in per_query.values() if {"G00", arm} <= v.keys()
        ]
        if pair:
            baseline = mean(a for a, _ in pair)
            after = mean(b for _, b in pair)
            comparisons[arm] = {
                "n": len(pair),
                "baseline": baseline,
                "after": after,
                "delta": after - baseline,
                "relative_delta": (after - baseline) / baseline if baseline else None,
                **{
                    label: sum(check(a, b) for a, b in pair)
                    for label, check in (
                        ("improved", lambda a, b: b > a),
                        ("degraded", lambda a, b: b < a),
                        ("tied", lambda a, b: b == a),
                    )
                },
            }
    conditions = {
        f"{b}-{a}": mean(v[b] - v[a] for v in eligible.values()) if eligible else None
        for a, b in (("G00", "G10"), ("G01", "G11"), ("G00", "G01"), ("G10", "G11"))
    }
    return {
        "comparisons": comparisons,
        "conditional_effects": conditions,
        "factorial": factorial(eligible, seed=42),
        "independent_unit": "article_family",
        "causal_p_value": "NOT_APPLICABLE_NONRANDOM_VERSION_COMPARISON",
    }


def historical(output, prior, provider):
    original = load(prior / "pilot_dataset.json")
    archive = load(prior / "e3_results.json")
    prereg = load(prior / "preregistration.json")
    gate = load(prior / "independent_replay.json")
    rows = archive["results"]
    assert (
        len(rows) == 960
        and len(original["families"]) == 20
        and len(original["queries"]) == 40
    )
    with (prior / "query_version_metrics.csv").open(encoding="utf-8-sig") as file:
        assert len(list(csv.DictReader(file))) == len(rows)
    dump(
        output,
        "01_EXP001独立复核/计数与来源.json",
        {
            "families": 20,
            "queries": 40,
            "article_versions": 80,
            "repeats_per_query_version": 1,
            "query_clusters_by_target_family": 20,
            "declared_query_family_id": "NOT_RECORDED",
            "algorithms": sorted({r["method"] for r in rows}),
            "layers": sorted({r["level"] for r in rows}),
            "tracks": 960,
            "db_observations": archive["db_replay"]["count"],
            "independent_replay_record": gate,
            "input_hash": digest(original),
            "preregistration": prereg["hash"],
            "model": archive["model_version"],
        },
    )
    audits = {}
    with isolated() as db:
        actual = pilot_retrieval.evaluate(db, provider, original)
    for name, storage in (("halfvec", "halfvec"),):

        class Alternate(LocalIndex):
            def __init__(self, db, provider, corpus, **_):
                super().__init__(db, provider, corpus, storage="halfvec")

        with isolated() as db, patch.object(pilot_retrieval, "LocalIndex", Alternate):
            alternate = pilot_retrieval.evaluate(db, provider, original)
        audits[name] = alternate

    def scores(records):
        relevant = [
            r["metrics"]
            for r in records
            if (r["arm"], r["method"], r["level"]) == ("G11", "RRF", "chunk")
        ]
        return {k: mean(x[k] for x in relevant) for k in ("Hit@1", "Recall@3")}

    dump(
        output,
        "02_中间与最终实验差异/精度复跑.json",
        {
            "archive": scores(rows),
            "vector": scores(actual["results"]),
            "halfvec": scores(audits["halfvec"]["results"]),
            "vector_rows_equal_archive": actual["results"] == rows,
            "vector_snapshots_equal_archive": actual["snapshots"]
            == archive["snapshots"],
            "halfvec_snapshot_hashes": sorted(audits["halfvec"]["snapshots"]),
            "vector_snapshot_hashes": sorted(actual["snapshots"]),
            "fixed_dataset_hash": digest(original),
            "fixed_model": provider.provider_version,
        },
    )
    for key, value in (("vector", actual), ("halfvec", audits["halfvec"])):
        stream(output, f"02_中间与最终实验差异/{key}_排序.jsonl", value["results"])

    entries, _ = pilot_retrieval.entries(original["families"])
    by_id = {str(x.id): x for x in entries}
    by_version = Counter()
    chunk_position = {}
    for item in entries:
        if item.level == "chunk":
            by_version[item.version] += 1
            chunk_position[item.id] = by_version[item.version]
    raw = {(q["query_id"]): q for q in original["queries"]}
    families = {f["family"]: f for f in original["families"]}
    summary = defaultdict(dict)
    all_traces = []
    for row in rows:
        if row["level"] != "chunk":
            continue
        q = raw[row["query_id"]]
        family = families[q["target"]]
        eligible_index = {
            item_id: (pos, section)
            for pos, (item_id, section) in enumerate(
                (member for member in archive["snapshots"][row["snapshot"]]["members"]),
                1,
            )
        }
        chunks = []
        seen = set()
        ranked = {x["item"]: x["rank"] for x in row["ranking"]}
        for key in sorted(eligible_index, key=lambda x: (ranked.get(x, 100000), x)):
            item = by_id[key]
            same = item.family == q["target"]
            found = [
                f"{item.family}/F{i + 1}"
                for i, quote in enumerate(family["protected_facts"])
                if same and quote in item.body
            ]
            kind = (
                "summary"
                if item.section.startswith("条款摘要")
                else "table"
                if item.section.startswith("条件与")
                else "original"
            )
            record = {
                "query_id": row["query_id"],
                "article_family_id": item.family,
                "article_version_id": str(item.version),
                "arm_id": row["arm"],
                "chunk_id": key,
                "chunk_hash": content_hash(item.body),
                "chunk_position": chunk_position[item.id],
                "relevance_grade": int(key in row["relevant"]),
                "rank": ranked.get(key),
                "retrieval_method": row["method"],
                "source_fact_ids": found,
                "source_sentence_ids": [f"{fact}/source_sentence" for fact in found],
                "qualification_ids": [f"{fact}/literal_scope" for fact in found],
                "is_duplicate_evidence": bool(seen & set(found)),
                "is_summary": kind == "summary",
                "is_table": kind == "table",
                "is_original_body": kind == "original",
                "text": item.body,
            }
            seen.update(found)
            chunks.append(record)
        all_traces.extend(chunks)
        if row["method"] == "RRF":
            summary[row["query_id"]][row["arm"]] = {
                "metrics": row["metrics"],
                "relevant_total": len(row["relevant"]),
                "top_counts": {
                    k: sum(
                        c["relevance_grade"]
                        for c in chunks
                        if c["rank"] and c["rank"] <= k
                    )
                    for k in (1, 3, 5)
                },
                "all_relevant": [c for c in chunks if c["relevance_grade"]],
                "top5": [c for c in chunks if c["rank"] and c["rank"] <= 5],
                "all_ranks": {c["chunk_id"]: c["rank"] for c in chunks if c["rank"]},
            }
    stream(output, "03_Recall下降逐例归因/历史逐切片.jsonl", all_traces)
    cases = []
    for ident, arms in summary.items():
        q = raw[ident]
        family = families[q["target"]]
        before, after = (arms[k] for k in ("G00", "G11"))
        needed = (
            f"{family['family']}/F{family['protected_facts'].index(q['evidence']) + 1}"
        )
        top = lambda side: set().union(
            *(set(c["source_fact_ids"]) for c in side["top5"] if c["rank"] <= 3)
        )
        recovered = any(needed in c["source_fact_ids"] for c in after["all_relevant"])
        reasons = []
        if after["relevant_total"] > before["relevant_total"]:
            reasons.append("DENOMINATOR_EXPANSION")
        if needed in top(before) and needed not in top(after):
            reasons.append("REQUIRED_FACT_OUTSIDE_TOP3")
        if not recovered:
            reasons.append("REQUIRED_FACT_ABSENT_IN_VERSION")
        if before["top_counts"][3] != after["top_counts"][3]:
            reasons.append("RANK_CHANGE")
        if any(c["is_duplicate_evidence"] for c in after["top5"] if c["rank"] <= 3):
            reasons.append("DUPLICATE_EVIDENCE_IN_TOP3")
        cases.append(
            {
                "query": q,
                "baseline": before,
                "combined": after,
                "needed": needed,
                "reasons": reasons,
                "recall_delta": after["metrics"]["Recall@3"]
                - before["metrics"]["Recall@3"],
                "original": family["versions"]["G00"]["text"],
                "revised": family["versions"]["G11"]["text"],
            }
        )
    dump(output, "03_Recall下降逐例归因/40问成对.json", cases)
    selected = sorted(cases, key=lambda c: c["recall_delta"])
    selected = [c for c in selected if c["recall_delta"] < 0] + [
        c for c in selected if c["recall_delta"] >= 0
    ][: max(0, 10 - sum(c["recall_delta"] < 0 for c in selected))]
    dump(output, "13_典型成功与退化案例/完整案例.json", selected)
    stats = {
        metric: paired_report(
            [
                (raw[q]["target"], q, a, v["metrics"][metric])
                for q, arms in summary.items()
                for a, v in arms.items()
            ]
        )
        for metric in ("Hit@1", "Recall@3")
    }
    dump(output, "12_统计分析及交互效应/旧Pilot逐单位.json", stats)


def hard(output, provider):
    data = build()
    locked = load(ASSET.with_suffix(".lock.json"))
    assert fingerprint(data) == locked["hash_words"].replace(" ", "")
    policy = ChunkPolicy()
    arts = {x["id"]: x for x in data["articles"]}
    facts = {x["id"]: x for x in data["facts"]}
    by_family = defaultdict(list)
    for item in facts.values():
        by_family[item["family"]].append(item)
    cache = {}
    corpus = {q["query"] for q in data["queries"]}
    registry = []
    for ident, a in arts.items():
        for arm, body in a["versions"].items():
            registry.append(
                {
                    "id": ident,
                    "version": arm,
                    "sha256": content_hash(body),
                    "split": a["split"],
                    "brand": a["brand"],
                    "family": a["family"],
                    "article_template": a["template_family"],
                }
            )
            spans = slice_document(body, policy)
            cache[ident, arm] = (body, spans)
            corpus.add(body)
            corpus.update(b.chunk_text for b in spans)
    dump(
        output,
        "05_困难检索基准/dataset_manifest.json",
        {
            "sha256": fingerprint(data),
            "articles": len(arts),
            "queries": len(data["queries"]),
            "target_families": 42,
            "label": "HUMAN_GOLD_NOT_AVAILABLE",
            "source": "AUTHORED_SYNTHETIC_SOURCE",
        },
    )
    table(output, "05_困难检索基准/article_registry.csv", registry)
    table(output, "05_困难检索基准/query_registry.csv", data["queries"])
    stream(output, "07_事实及限定条件参考标签/fact_gold.jsonl", data["facts"])
    stream(output, "07_事实及限定条件参考标签/qualifier_gold.jsonl", data["qualifiers"])
    dump(output, "05_困难检索基准/competition_pool.json", data["competition"])
    dump(output, "06_完整查询与竞争语料/全文与各版本.json", data["articles"])
    dump(
        output,
        "05_困难检索基准/split_manifest.json",
        {
            split: {
                "targets": [
                    a["id"]
                    for a in arts.values()
                    if a["target"] and a["split"] == split
                ],
                "brands": sorted(
                    {a["brand"] for a in arts.values() if a["split"] == split}
                ),
                "expressions": sorted(
                    {
                        q["expression_family"]
                        for q in data["queries"]
                        if q["split"] == split
                    }
                ),
            }
            for split in ("development", "calibration", "holdout")
        },
    )
    dump(
        output,
        "05_困难检索基准/label_provenance.json",
        {
            "human": "HUMAN_GOLD_NOT_AVAILABLE",
            "labels": "FROZEN_AUTHORED_SYNTHETIC_EXACT_SOURCE_SPANS",
            "model_derived": False,
        },
    )
    blind = [
        {
            "query_id": q["id"],
            "question": q["query"],
            "candidate_ids": data["competition"][q["target"]],
            "relevance": None,
            "facts": None,
            "reviewer": None,
        }
        for q in data["queries"]
    ]
    stream(output, "08_独立人工盲审待标注包/待标注.jsonl", blind)
    dump(
        output,
        "08_独立人工盲审待标注包/盲审候选原文.json",
        {a["id"]: a["versions"]["G00"] for a in arts.values()},
    )
    dump(
        output,
        "09_四臂实际检索实验/预注册.json",
        {
            "dataset_hash": fingerprint(data),
            "model": provider.provider_version,
            "slice": policy.version,
            "methods": ["wp06_bm25", "BGE_M3_PGVECTOR", "RRF"],
            "wp06_tokenizer": TOKENIZER_VERSION,
            "bm25": {"k1": 1.2, "b": 0.75},
            "rrf_k": 60,
            "evidence_budget": 120,
            "ks": [1, 3, 5],
            "design": "DETERMINISTIC_WITHIN_FAMILY",
            "repeats": 1,
            "formal_strategy_runs": 0,
        },
    )
    rows = []
    qrels = []
    snapshots = {}
    time = perf_counter()
    with isolated() as db:
        index = LocalIndex(db, provider, corpus, storage="vector")
        for q in data["queries"]:
            target = q["target"]
            base = {}
            required = frozenset(q["required"])
            for arm in arts[target]["versions"]:
                ndocs = {}
                chunks = {}
                metadata = {}
                for ident in data["competition"][target]:
                    version = arm if ident == target else "G00"
                    body, items = cache[ident, version]
                    ndocs[ident] = body
                    for c in items:
                        key = f"{ident}/{version}/{c.chunk_index}"
                        chunks[key] = c.chunk_text
                        occurrences = [
                            f for f in by_family[target] if f["text"] in c.chunk_text
                        ]
                        accept = (
                            frozenset(f["id"] for f in occurrences)
                            if ident == target
                            else frozenset()
                        )
                        wrong = (
                            frozenset(f"{ident}/{f['id']}" for f in occurrences)
                            if ident != target
                            else frozenset()
                        )
                        qual = (
                            frozenset(f["qualifier_id"] for f in occurrences)
                            if ident == target
                            else frozenset()
                        )
                        metadata[key] = Evidence(
                            key, c.token_count, accept, qual, wrong
                        )
                frozen = {
                    key: 1 for key, val in metadata.items() if val.facts & required
                }
                qrels.extend(
                    {"query": q["id"], "group": arm, "chunk": key, "grade": grade}
                    for key, grade in frozen.items()
                )
                snapshot = digest(
                    {
                        "article": {k: content_hash(b) for k, b in ndocs.items()},
                        "chunk": {k: content_hash(b) for k, b in chunks.items()},
                    }
                )
                snapshots[snapshot] = {
                    "article": {k: content_hash(b) for k, b in ndocs.items()},
                    "chunks": {k: content_hash(b) for k, b in chunks.items()},
                }
                article_rank = rank(q["query"], ndocs, index)
                chunk_rank = rank(q["query"], chunks, index)
                qf = frozenset(facts[id_]["qualifier_id"] for id_ in required)
                for method, ranking in chunk_rank.items():
                    ids = [hit["key"] for hit in ranking]
                    ranked = [metadata[key] for key in ids]
                    if arm == "G00":
                        base[method] = {
                            k: frozenset().union(*(h.facts for h in ranked[:k]))
                            & required
                            for k in (1, 3, 5)
                        }
                    rows.append(
                        {
                            "query": q["id"],
                            "family": target,
                            "arm": arm,
                            "split": q["split"],
                            "sector": q["sector"],
                            "intent": q["intent"],
                            "method": method,
                            "snapshot": snapshot,
                            "article_rank": article_rank[method],
                            "chunk_rank": ranking,
                            "article_metrics": ranking_summary(
                                [hit["key"] for hit in article_rank[method]],
                                {target: 1} if required else {},
                            ),
                            "chunk_metrics": ranking_summary(ids, frozen),
                            "fact_metrics": {
                                k: evaluate(
                                    ranked,
                                    Reference(
                                        required,
                                        qf,
                                        base[method][k],
                                        q["external_required"],
                                    ),
                                    k=k,
                                    budget=120,
                                )
                                for k in (1, 3, 5)
                            },
                            "bindings": [
                                {
                                    "id": h.chunk_id,
                                    "facts": sorted(h.facts),
                                    "qualifiers": sorted(h.qualifiers),
                                    "wrong": sorted(h.wrong_entities),
                                    "tokens": h.tokens,
                                }
                                for h in ranked
                            ],
                        }
                    )
        technical = {
            "vector_hash": index.snapshot,
            "embedded": len(corpus),
            "embed_seconds": index.embedding_seconds,
            "seconds": perf_counter() - time,
            "postgres": db.exec_driver_sql("SHOW server_version").scalar_one(),
            "pgvector": db.exec_driver_sql(
                "SELECT extversion FROM pg_extension WHERE extname='vector'"
            ).scalar_one(),
        }
    stream(output, "11_逐查询逐版本机器记录/检索轨迹.jsonl", rows)
    dump(output, "09_四臂实际检索实验/索引快照.json", snapshots)
    table(output, "05_困难检索基准/relevance_qrels.csv", qrels)
    dump(output, "15_性能与资源/真实本地.json", technical)
    report = {}
    for name in (
        "recall@3",
        "hit@1",
        "fact_coverage",
        "fact_coverage_context_budget",
        "complete_answer",
        "wrong_entity_rate",
    ):
        select = []
        for r in rows:
            if r["split"] != "holdout" or r["method"] != "rrf":
                continue
            if name in ("recall@3", "hit@1"):
                score = r["chunk_metrics"].get(name)
            else:
                score = r["fact_metrics"][3]["metrics"][name]["value"]
            if score is not None:
                select.append((r["family"], r["query"], r["arm"], score))
        report[name] = paired_report(select)
    dump(output, "12_统计分析及交互效应/困难组留出.json", report)
    breakdown = defaultdict(list)
    for r in rows:
        if r["method"] == "rrf" and r["split"] == "holdout":
            for key in ("industry=" + r["sector"], "query_type=" + r["intent"], "all"):
                breakdown[key, r["arm"]].append(r)
    table(
        output,
        "10_消融实验/消融和亚组.csv",
        [
            {
                "group": g,
                "arm": a,
                "queries": len(samples),
                "article_ceiling": sum(
                    r["article_metrics"].get("hit@1") == 1 for r in samples
                ),
                **{
                    m: mean(vals)
                    if (
                        vals := [
                            r["fact_metrics"][3]["metrics"][m]["value"]
                            for r in samples
                            if r["fact_metrics"][3]["metrics"][m]["value"] is not None
                        ]
                    )
                    else None
                    for m in (
                        "fact_coverage",
                        "fact_coverage_context_budget",
                        "wrong_entity_rate",
                        "evidence_redundancy",
                    )
                },
            }
            for (g, a), samples in sorted(breakdown.items())
        ],
    )


def main():
    parser = argparse.ArgumentParser()
    for flag in ("output", "prior", "model", "tokenizer"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument(
        "--only", choices=("historical", "hard", "both"), default="both"
    )
    args = parser.parse_args()
    model = LocalOnnxEmbedding(
        args.model, args.tokenizer, provider_version=args.version
    )
    if args.only in {"historical", "both"}:
        historical(args.output, args.prior, model)
    if args.only in {"hard", "both"}:
        hard(args.output, model)


if __name__ == "__main__":
    main()

