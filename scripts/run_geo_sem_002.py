"""Execute the frozen GEO-SEM-002 corpus with a real offline retrieval provider."""

import argparse
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from uuid import UUID, uuid5

from run_geo_sem_001 import Dense, dump, lines, memory_peak, parse_passages

from geo.benchmark.longform import dataset
from geo.benchmark.sem002_corpus import corpus
from geo.document_processing.ir import parse_document
from geo.experiments.query_relevance import admit, rank_query
from geo.experiments.sentence_evidence import assess, extract
from geo.experiments.source_preview_sem002 import restore, structure
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding


def run_fair(output, prior, dense):
    _, long = dataset()
    thresholds = json.loads(
        (prior / "04_六种检索方法对照/开发集阈值.json").read_text(encoding="utf-8")
    )["paragraph"]
    assert set(thresholds) == {"R0", "R1", "R2", "R3", "R4"}
    records = []
    docs = [(row, parse_passages(row["article_id"], row["article"])) for row in long]
    dense.preload([p.text for _, ps in docs for p in ps])
    dense.preload([q["text"] for row, _ in docs for q in row["queries"]])
    for row, ps in docs:
        for n, q in enumerate(row["queries"]):
            ranks = rank_query(q["text"], ps, dense)
            records.append(
                {
                    "key": f"{row['article_id']}-{n}",
                    "expected": q["expected"],
                    "query": q["text"],
                    "candidate_ids": [p.key for p in ps],
                    "rankings": {
                        method + "_" + mode: [
                            asdict(hit) for hit in admit(hits, threshold)
                        ]
                        for method, hits in ranks.items()
                        for mode, threshold in (
                            ("native", None),
                            ("calibrated", thresholds[method]),
                        )
                    },
                }
            )
    lines(output, "01_SEM001公平对照复核/固定候选双口径.jsonl", records)
    findings = json.loads(
        (prior / "05_文章及段落相关性评测/留出集指标.json").read_text(encoding="utf-8")
    )
    dump(output, "01_SEM001公平对照复核/SEM001留出集指标_原始.json", findings)
    evidence = (prior / "04_六种检索方法对照/paragraph_逐条排名.jsonl").read_text(
        encoding="utf-8"
    )
    annotations = {
        x["case_id"]: x
        for line in (prior / "03_中文查询挑战集/挑战集_合成.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if (x := json.loads(line))
    }
    paired = []
    for line in evidence.splitlines():
        row = json.loads(line)
        if row["split"] != "holdout":
            continue
        annotated = annotations[row["case_id"]]
        gold = annotated["paragraph_grades"]
        if annotated["support"] == "UNKNOWN":
            continue
        for mode in ("native", "calibrated"):
            outcomes = {}
            for method, hits in row["ranking"].items():
                surviving = [
                    h
                    for h in hits
                    if mode == "native" or h["confidence"] >= thresholds[method]
                ]
                outcomes[method] = (
                    (surviving[0]["key"] in gold if gold else not surviving)
                    if surviving
                    else not gold
                )
            paired.append(
                {
                    "id": row["case_id"],
                    "query": annotated["query"],
                    "mode": mode,
                    "results": outcomes,
                    "vs_R0": {
                        m: "WIN"
                        if ok and not outcomes["R0"]
                        else "LOSS"
                        if not ok and outcomes["R0"]
                        else "TIE"
                        for m, ok in outcomes.items()
                    },
                }
            )
    lines(output, "01_SEM001公平对照复核/逐问题配对胜负.jsonl", paired)


def run_suite(output, dense):
    manifest, cases = corpus()
    locked = json.loads(
        (
            Path(__file__).resolve().parents[1]
            / "configs/benchmark/sem002_cases_zh.lock.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest["sha256"] == locked["sha256"].replace(" ", "")
    by_family = {}
    records = []
    preview_example = None
    clock = perf_counter()
    for row in cases:
        family = row["family"]
        raw = row["text"].encode()
        if family not in by_family:
            ir = parse_document(
                raw,
                "markdown",
                version_id=uuid5(UUID(int=1), family),
                tenant_id=UUID(int=2),
                source_uri="semantic-test:synthetic",
                parser_version="wp08-ir-3",
            )
            by_family[family] = (
                ir,
                extract(raw, ir),
                parse_passages(family, row["text"]),
            )
        ir, items, ps = by_family[family]
        lookup = {str(b.block_index): b for b in ir.blocks}
        time = perf_counter()
        rank = rank_query(row["query"], ps, dense)["R2"]
        ids = [lookup[hit.key].block_id for hit in rank[:5]]
        judgement = assess(row["query"], items, ids)
        trial = structure(
            raw, ir, judgement, items, frozen=frozenset(), max_inserted=24
        )
        if trial and preview_example is None:
            from difflib import unified_diff

            preview_example = {
                "original": row["text"],
                "after": trial.candidate.decode(),
                "diff": list(
                    unified_diff(
                        row["text"].splitlines(), trial.candidate.decode().splitlines()
                    )
                ),
                "restored": restore(trial) == raw,
                "wp13_component": trial.wp13_component,
            }
        support = {
            key
            for sub in judgement.subquestions
            for key in (*sub.support_ids, *sub.contradiction_ids)
        }
        predicted = [e for e in items if e.evidence_id in support]
        gold = {
            b.block_id
            for b in ir.blocks
            if b.original_text in row["reference_paragraphs"]
        }
        # Derive the reference sentence from the frozen authored paragraph and
        # attribute, independent of what the extraction algorithm returned.
        import re

        reference_texts = set()
        for paragraph in row["reference_paragraphs"]:
            if row["kind"] in {"限定条件", "结构优化"}:
                reference_texts.update(re.findall(r"[^。！？]+[。！？]?", paragraph))
                continue
            for sentence in re.findall(r"[^。！？]+[。！？]?", paragraph):
                reference_patterns = {
                    "时间归属": "开放",
                    "否定回答": "住宿",
                    "否定保持": "住宿",
                }
                if row["kind"] in reference_patterns:
                    if reference_patterns[row["kind"]] in sentence:
                        reference_texts.add(sentence)
                elif (
                    "价格为" in sentence
                    and sentence.split("价格为", 1)[0] in row["query"]
                ):
                    reference_texts.add(sentence)
        parents = {
            e.sentence_id: e.text for e in items if e.evidence_id == e.sentence_id
        }
        predicted_texts = {parents[e.sentence_id] for e in predicted}
        sentence_tp = len(predicted_texts & reference_texts)
        sentence_fp = len(predicted_texts - reference_texts)
        sentence_fn = len(reference_texts - predicted_texts)
        records.append(
            {
                "id": row["id"],
                "kind": row["kind"],
                "split": row["split"],
                "industry": row["industry"],
                "actual": judgement.status,
                "expected": row["status"],
                "judgment": asdict(judgement),
                "scope_block_gold": [str(x) for x in gold],
                "retrieval_hit": {k: bool(set(ids[:k]) & gold) for k in (1, 3, 5)},
                "answer_paragraphs": bool(gold),
                "sentence_tp": sentence_tp,
                "sentence_fp": sentence_fp,
                "sentence_fn": sentence_fn,
                "supported_block_ids": sorted({str(e.block_id) for e in predicted}),
                "evidence": [asdict(e) for e in predicted],
                "preview": trial.wp13_component if trial else "NO_PREVIEW",
                "formal_slot": "NOT_RUN_CORPUS",
                "latency_seconds": perf_counter() - time,
            }
        )
    if preview_example:
        dump(output, "07_原文与优化稿全文对照/合成前后全文.json", preview_example)
    lines(
        output,
        "09_算法评测及混淆矩阵/逐例实测.jsonl",
        json.loads(json.dumps(records, default=str)),
    )
    groups = defaultdict(list)
    for r in records:
        groups[r["split"]].append(r)
        groups[r["split"] + "/" + r["industry"]].append(r)
        groups[r["split"] + "/" + r["kind"]].append(r)
    report = {}
    for name, r in groups.items():
        n = len(r)
        tp, fp, fn = (
            sum(x[k] for x in r) for k in ("sentence_tp", "sentence_fp", "sentence_fn")
        )
        ans = sum(x["answer_paragraphs"] for x in r)
        report[name] = {
            "count": n,
            "accuracy": sum(x["actual"] == x["expected"] for x in r) / n,
            "confusion": Counter(x["expected"] + "→" + x["actual"] for x in r),
            "paragraph_recall": {
                k: sum(x["retrieval_hit"][k] for x in r) / ans if ans else None
                for k in (1, 3, 5)
            },
            "sentence": {
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "precision": tp / (tp + fp) if tp + fp else None,
                "recall": tp / (tp + fn) if tp + fn else None,
                "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
            },
            "negative_accepted": sum(
                x["actual"] == "SUPPORTED" and x["expected"] != "SUPPORTED" for x in r
            ),
            "supported_wrong_external_request": sum(
                x["actual"] == "EXTERNAL_FACT_REQUIRED" and x["expected"] == "SUPPORTED"
                for x in r
            ),
            "contradiction_missed": sum(
                x["expected"] == "CONTRADICTED" and x["actual"] != "CONTRADICTED"
                for x in r
            ),
            "preview": Counter(x["preview"] for x in r),
            "planning_not_run_for_corpus": True,
            "structure_review": sum(x["judgment"]["structure_allowed"] for x in r),
        }
    dump(output, "09_算法评测及混淆矩阵/指标.json", report)
    dump(
        output,
        "11_性能与资源消耗/CPU本地.json",
        {
            "benchmark_seconds": perf_counter() - clock,
            "peak_working_set_bytes": memory_peak(),
            "model_vector_space": dense.provider.provider_version,
            "batches": dense.batches,
            "nli": "NOT_RUN",
            "2GiB": "NEEDS_ENVIRONMENT_TEST",
        },
    )


def main():
    p = argparse.ArgumentParser()
    for name in ("model", "tokenizer", "output", "prior"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--version", required=True)
    a = p.parse_args()
    dense = Dense(LocalOnnxEmbedding(a.model, a.tokenizer, provider_version=a.version))
    run_suite(a.output, dense)
    run_fair(a.output, a.prior, dense)


if __name__ == "__main__":
    main()
