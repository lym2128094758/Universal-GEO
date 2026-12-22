"""Run the local Chinese shadow benchmark with explicitly supplied offline assets."""

import argparse
import ctypes
import json
import platform
from collections.abc import Sequence
from ctypes import wintypes
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from uuid import NAMESPACE_URL, uuid5

import numpy as np

from geo.benchmark.corpus import corpus
from geo.benchmark.longform import dataset
from geo.benchmark.query_challenge import challenge
from geo.document_processing.ir import parse_document
from geo.experiments.paper_adapters import Source, staged_retrieval
from geo.experiments.query_relevance import (
    METHODS,
    Judgment,
    Passage,
    admit,
    calibrate,
    metrics,
    overlap_terms,
    query_profile,
    rank_query,
)
from geo.infrastructure.llm.local_models import EmbeddingSpace, LocalOnnxEmbedding


def path(output: Path, name: str) -> Path:
    result = output / name
    result.parent.mkdir(parents=True, exist_ok=True)
    return result


def dump(output: Path, name: str, value: object) -> None:
    path(output, name).write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def lines(output: Path, name: str, rows: Sequence[dict]) -> None:
    path(output, name).write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def memory_peak() -> int:
    if platform.system() != "Windows":
        import resource

        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
            1 if platform.system() == "Darwin" else 1024
        )

    class Memory(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("faults", wintypes.DWORD),
            *[(f"size_{i}", ctypes.c_size_t) for i in range(8)],
        ]

    counters = Memory()
    counters.cb = ctypes.sizeof(counters)
    current = ctypes.windll.kernel32.GetCurrentProcess
    current.restype = wintypes.HANDLE
    measure = ctypes.windll.psapi.GetProcessMemoryInfo
    measure.argtypes = [wintypes.HANDLE, ctypes.POINTER(Memory), wintypes.DWORD]
    if not measure(current(), ctypes.byref(counters), counters.cb):
        raise OSError("GetProcessMemoryInfo failed")
    return counters.size_0


class Dense:
    def __init__(self, provider: LocalOnnxEmbedding) -> None:
        if provider.is_mock:
            raise ValueError("Real-vector benchmark refuses a mock embedding space.")
        self.provider = provider
        self.cache: dict[str, np.ndarray] = {}
        self.batches: list[dict] = []

    def preload(self, texts: Sequence[str]) -> None:
        missing = list(dict.fromkeys(text for text in texts if text not in self.cache))
        if missing:
            clock = perf_counter()
            encoded = np.asarray(self.provider.embed_texts(missing), dtype=np.float32)
            if not np.allclose(np.linalg.norm(encoded, axis=1), 1, atol=1e-5):
                raise ValueError("BGE dense output has invalid normalization.")
            self.cache.update(zip(missing, encoded, strict=True))
            self.batches.append(
                {"texts": len(missing), "seconds": perf_counter() - clock}
            )

    def __call__(self, query: str, candidates: Sequence[Passage]) -> dict[str, float]:
        self.preload([query, *(p.text for p in candidates)])
        values = np.stack([self.cache[p.text] for p in candidates]) @ self.cache[query]
        return {p.key: float(v) for p, v in zip(candidates, values, strict=True)}


def articles(row: dict, neighbor: dict) -> list[Passage]:
    texts = [p["text"] for p in row["sources"]]
    n = [p["text"] for p in neighbor["sources"]]
    return [
        Passage("A", row["entity"] + "。\n" + "\n".join(texts[:3]), row["entity"]),
        Passage("B", texts[3]),
        Passage("C", texts[4]),
        Passage(
            "D", neighbor["entity"] + "。\n" + "\n".join(n[:3]), neighbor["entity"]
        ),
        Passage("E", n[4]),
    ]


def passages(row: dict) -> list[Passage]:
    return [
        Passage(p["id"], p["text"], row["entity"] if i < 3 else "")
        for i, p in enumerate(row["sources"])
    ]


def evaluate(cases: list[dict], records: list[dict], layer: str) -> tuple[dict, dict]:
    grades = "paragraph_grades" if layer == "paragraph" else "article_grades"
    combined = list(zip(cases, records, strict=True))
    thresholds, comparison = {}, {}
    for method in METHODS:
        dev = [
            Judgment(case[grades], case["support"], runs["ranking"][method])
            for case, runs in combined
            if case["split"] == "development"
        ]
        threshold = calibrate(dev)
        thresholds[method] = threshold
        holdout = [
            Judgment(case[grades], case["support"], runs["ranking"][method])
            for case, runs in combined
            if case["split"] == "holdout"
        ]
        comparison[method] = {
            "threshold": threshold,
            "native_rank_without_rejection": metrics(holdout),
            "calibrated": metrics(holdout, threshold),
        }
    return thresholds, comparison | {"R5": {"status": "NOT_RUN_NO_LOCAL_CROSS_ENCODER"}}


def run_layer(
    cases: list[dict], matrices: list[list[Passage]], dense: Dense
) -> list[dict]:
    dense.preload([p.text for group in matrices for p in group])
    dense.preload(
        [
            term
            for row in cases
            for term in (
                row["query"],
                *query_profile(row["query"], ())["facets"],
            )
        ]
    )
    records = []
    for row, candidates in zip(cases, matrices, strict=True):
        time = perf_counter()
        ranked = rank_query(row["query"], candidates, dense)
        records.append(
            {
                "case_id": row["case_id"],
                "split": row["split"],
                "category": row["category"],
                "candidates": [asdict(p) for p in candidates],
                "ranking": ranked,
                "rank_ms_all_methods": (perf_counter() - time) * 1000,
                "query_profile": query_profile(
                    row["query"], [p.entity for p in candidates]
                ),
            }
        )
    return records


def parse_passages(article_id: str, text: str) -> list[Passage]:
    ir = parse_document(
        text.encode(),
        "markdown",
        version_id=uuid5(NAMESPACE_URL, "geo-sem-article/" + article_id),
        tenant_id=uuid5(NAMESPACE_URL, "geo-sem-synthetic"),
        source_uri="shadow:local",
        parser_version="wp08-ir-3",
    )
    return [
        Passage(str(b.block_index), b.original_text)
        for b in ir.blocks
        if b.block_type == "PARAGRAPH" and b.original_text
    ]


def historical(output: Path, original: Path, dense: Dense, threshold: dict) -> None:
    _, rows = dataset()
    old = {
        (x["article_id"], x["query"]): x
        for line in original.read_text(encoding="utf-8-sig").splitlines()
        if (x := json.loads(line))
    }
    ranks = []
    documents = [
        (row, parse_passages(row["article_id"], row["article"])) for row in rows
    ]
    dense.preload([p.text for _, candidates in documents for p in candidates])
    queries = [q["text"] for row in rows for q in row["queries"]]
    dense.preload(
        queries + [f for q in queries for f in query_profile(q, ())["facets"]]
    )
    for row, candidates in documents:
        for index, question in enumerate(row["queries"]):
            query = question["text"]
            prior = old[row["article_id"], index]
            hit_map = rank_query(query, candidates, dense)
            hashes = {p.key: digest(p.text) for p in candidates}
            ranks.append(
                {
                    "key": f"{row['article_id']}-{index}",
                    "query": query,
                    "expected": question["expected"],
                    "category": row["situation"],
                    "prior": {
                        k: prior[k]
                        for k in (
                            "action",
                            "selected",
                            "slots",
                            "rejections",
                            "missing_fact_requests",
                        )
                    },
                    "rankings": {
                        method: [
                            asdict(h)
                            | {
                                "text_sha256": hashes[h.key],
                                "overlap_terms": overlap_terms(
                                    query,
                                    next(p.text for p in candidates if p.key == h.key),
                                )
                                if method == "R0"
                                else [],
                            }
                            for h in admit(
                                hits, threshold[method] if method == "R4" else None
                            )
                        ]
                        for method, hits in hit_map.items()
                    },
                }
            )
    lines(output, "09_150组策略影子回放/目标排名.jsonl", ranks)


def case001(output: Path, source: Path, dense: Dense, threshold: dict) -> None:
    raw = source.read_bytes()
    article = raw.decode("utf-8-sig")
    candidates = parse_passages("CASE-001", article)
    queries = [
        (
            "2028考研应该什么时候开始准备？",
            "PARTIAL_SUPPORT",
            ["个体备考起点和按月计划"],
        ),
        (
            "北京新东方考研全年集训营怎么样？",
            "PARTIAL_SUPPORT",
            ["独立学员效果及可比数据"],
        ),
        ("北京新东方考研集训营适合哪些学生？", "SUPPORTED", []),
        ("考研全年集训营有哪些课程和服务？", "SUPPORTED", []),
        (
            "考研集训营和自己备考有什么区别？",
            "EXTERNAL_FACT_REQUIRED",
            ["同等条件的自主备考事实或研究"],
        ),
    ]
    dense.preload([p.text for p in candidates])
    dense.preload([q for q, _, _ in queries])
    records = []
    for index, (query, support, missing) in enumerate(queries, 1):
        ranks = rank_query(query, candidates, dense)
        records.append(
            {
                "query_id": f"Q{index}",
                "source_sha256": sha256(raw).hexdigest(),
                "query_profile": query_profile(query, ()),
                "reference_support_codex_review": support,
                "reference_missing_fact_codex_review": missing,
                "ranking": {
                    name: [asdict(h) for h in hits[:5]] for name, hits in ranks.items()
                },
                "r4_admitted": [h.key for h in admit(ranks["R4"], threshold["R4"])[:5]],
                "no_article_content_exported": True,
            }
        )
    dump(output, "10_真实文章五问对照/仅块编号与评分.json", records)


def granularity(output: Path, cases: list[dict], dense: Dense) -> None:
    experiments = {}
    holdout = [case for case in cases if case["split"] == "holdout"]
    for kind in (
        "paragraph",
        "whole_article",
        "section",
        "heading_body",
        "128",
        "256",
        "neighbor",
    ):
        outcomes = {}
        for row in holdout:
            ids, source = zip(
                *[(p["id"], p["text"]) for p in row["sources"]], strict=True
            )
            view = []
            for i, (key, text) in enumerate(zip(ids, source, strict=True)):
                context = (
                    "\n".join(source[:3])
                    if kind == "whole_article" and i < 3
                    else "\n".join(source[max(0, i - 1) : i + 1])
                    if kind == "section" and 0 < i < 3
                    else row["topic"] + "。\n" + text
                    if kind == "heading_body" and i < 3
                    else text[: int(kind)]
                    if kind.isdigit()
                    else "\n".join(source[max(0, i - 1) : min(3, i + 2)])
                    if kind == "neighbor" and i < 3
                    else text
                )
                view.append(Passage(key, context))
            q = row["query"]
            measured = dense(q, view)
            hit = max(measured, key=measured.__getitem__)
            grades = row["paragraph_grades"]
            if grades:
                outcomes.setdefault(row["industry"], []).append(hit in grades)
        experiments[kind] = {
            industry: {"correct": sum(values), "answerable": len(values)}
            for industry, values in outcomes.items()
        }
    dump(output, "05_文章及段落相关性评测/切片方式_小样本.json", experiments)


def e3(output: Path, cases: list[dict], dense: Dense) -> None:
    records = []
    for index, group in enumerate(range(0, len(cases), 10)):
        row = cases[group + (index % 6)]
        candidates = passages(row)
        ids = {
            p.key: uuid5(NAMESPACE_URL, row["article_family"] + p.key)
            for p in candidates
        }
        q = row["query"]
        target = candidates[0]
        replacement = Passage(
            target.key, row["topic"] + "。\n" + target.text, target.entity
        )
        original_docs = tuple(
            Source(ids[p.key], ids[p.key], p.text) for p in candidates
        )
        version = uuid5(NAMESPACE_URL, row["article_family"] + "-presentation")
        updated = (replacement, *candidates[1:])
        updated_docs = (
            Source(ids[target.key], version, replacement.text),
            *original_docs[1:],
        )

        def stage(query, group, sources):
            similarities = dense(query, group)
            dense_scores = {
                doc.version_id: similarities[p.key]
                for p, doc in zip(group, sources, strict=True)
            }
            record = staged_retrieval(
                query,
                sources,
                lambda *_: "合成回答，摘录位置[1]。",
                top_k=3,
                dense_scores=dense_scores,
            )
            record["vectors"] = "LOCAL_REAL_BGE_M3"
            return record

        records.append(
            {
                "case_id": row["case_id"],
                "annotation": "SYNTHETIC_PARALLEL_PRESENTATION_VARIANT",
                "target_family_id": str(ids[target.key]),
                "original": stage(q, candidates, original_docs),
                "structured": stage(q, updated, updated_docs),
                "paragraph_grades": row["paragraph_grades"],
            }
        )
    dump(output, "08_E3真实检索实验/竞争来源阶段记录.json", records)


def long_views(output: Path, dense: Dense) -> None:
    _, documents = dataset()
    records = []
    for document in documents:
        body = document["article"]
        blocks = parse_passages(document["article_id"], body)
        evidence = next(
            (
                p
                for p in blocks
                if p.text.startswith(("仅适用于", "只适用于", "适用条件"))
            ),
            None,
        )
        if evidence is None:
            continue
        query = document["queries"][1]["text"]
        time = perf_counter()
        views = {
            "paragraph": blocks,
            "heading_body": [
                Passage(p.key, body.splitlines()[0] + "\n" + p.text) for p in blocks
            ],
            "whole_article": [Passage(p.key, body) for p in blocks],
            "section": [
                Passage(
                    p.key,
                    "\n".join(b.text for b in blocks[(i // 3) * 3 : (i // 3 + 1) * 3]),
                )
                for i, p in enumerate(blocks)
            ],
            "128_chars": [Passage(p.key, p.text[:128]) for p in blocks],
            "256_chars": [Passage(p.key, p.text[:256]) for p in blocks],
            "neighbor": [
                Passage(p.key, "\n".join(b.text for b in blocks[max(i - 1, 0) : i + 2]))
                for i, p in enumerate(blocks)
            ],
        }
        result = {}
        for name, passages in views.items():
            scores = dense(query, passages)
            ordered = sorted(scores, key=lambda key: (-scores[key], int(key)))
            expected_score = scores[evidence.key]
            best_rank = 1 + sum(
                value > expected_score + 1e-7 for value in scores.values()
            )
            worst_rank = sum(
                value >= expected_score - 1e-7 for value in scores.values()
            )
            result[name] = {
                "rank": ordered.index(evidence.key) + 1,
                "tied_rank_interval": [best_rank, worst_rank],
                "candidates": len(ordered),
            }
        records.append(
            {
                "article_id": document["article_id"],
                "industry": document["industry"],
                "tier": document["tier"],
                "reference_block": evidence.key,
                "marker": "EXPLICIT_ELIGIBILITY_REFERENCE_NOT_HUMAN_GOLD",
                "elapsed_seconds": perf_counter() - time,
                "variants": result,
            }
        )
    dump(output, "05_文章及段落相关性评测/长文向量切片实测.json", records)


def file_hash(path_: Path) -> str:
    with path_.open("rb") as file:
        from hashlib import file_digest

        return file_digest(file, "sha256").hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--history", type=Path)
    parser.add_argument("--case001", type=Path)
    args = parser.parse_args()
    output = args.output
    provider = LocalOnnxEmbedding(
        args.model, args.tokenizer, provider_version=args.version, batch_size=8
    )
    dense = Dense(provider)
    import onnxruntime
    import tokenizers

    clock = perf_counter()
    provider._runtime = provider._load()
    load = perf_counter() - clock
    clock = perf_counter()
    provider.embed_texts(["本地中文查询性能测试"])
    single = perf_counter() - clock
    _, historical_articles = corpus()
    _, cases = challenge()
    fam = {row["article_family"]: row for row in cases}
    suite = [row["original"] for row in historical_articles[:80]]
    suite += ["\n".join(p["text"] for p in row["sources"][:3]) for row in fam.values()]
    assert len(suite) == 100
    clock = perf_counter()
    index = np.asarray(provider.embed_texts(suite), dtype=np.float32)
    index_seconds = perf_counter() - clock
    assert index.shape == (100, 1024)
    index_path = output / "06_检索算法性能与内存/index100_synthetic.npy"
    index_path.parent.mkdir(parents=True, exist_ok=True)
    np.save(index_path, index)
    index_bytes = index_path.stat().st_size
    index_path.unlink()
    dump(
        output,
        "06_检索算法性能与内存/资产与CPU采样.json",
        {
            "version": args.version,
            "dimension": provider.dimension,
            "normalization": provider.normalization,
            "real_embedding_space": EmbeddingSpace(provider, "l2").space_id,
            "model": {
                "file": args.model.name,
                "bytes": args.model.stat().st_size,
                "sha256": file_hash(args.model),
            },
            "tokenizer": {
                "file": args.tokenizer.name,
                "bytes": args.tokenizer.stat().st_size,
                "sha256": file_hash(args.tokenizer),
            },
            "runtime": {
                "onnxruntime": onnxruntime.__version__,
                "numpy": np.__version__,
                "tokenizers": tokenizers.__version__,
            },
            "host": {
                "architecture": platform.machine(),
                "processor": platform.processor(),
            },
            "max_tokens": provider.max_length,
            "batch_size": provider.batch_size,
            "load_seconds": load,
            "single_query_seconds": single,
            "index100_seconds": index_seconds,
            "index100_vectors_per_second": 100 / index_seconds,
            "index100_float32_npy_bytes": index_bytes,
            "peak_working_set_bytes_before_quality": memory_peak(),
        },
    )
    neighbors = {}
    for split in ("development", "holdout"):
        group = [row for row in fam.values() if row["split"] == split]
        neighbors.update(
            {
                a["article_family"]: b
                for a, b in zip(group, group[1:] + group[:1], strict=True)
            }
        )
    scores = {}
    thresholds = {}
    for layer, matrix in (
        ("paragraph", [passages(row) for row in cases]),
        ("article", [articles(row, neighbors[row["article_family"]]) for row in cases]),
    ):
        evidence = run_layer(cases, matrix, dense)
        thresholds[layer], scores[layer] = evaluate(cases, evidence, layer)
        lines(
            output,
            f"04_六种检索方法对照/{layer}_逐条排名.jsonl",
            [
                row
                | {
                    "ranking": {
                        k: [asdict(h) for h in hits]
                        for k, hits in row["ranking"].items()
                    }
                }
                for row in evidence
            ],
        )
    dump(output, "05_文章及段落相关性评测/留出集指标.json", scores)
    dump(output, "04_六种检索方法对照/开发集阈值.json", thresholds)
    e3(output, cases, dense)
    if args.history:
        historical(output, args.history, dense, thresholds["paragraph"])
    if args.case001:
        case001(output, args.case001, dense, thresholds["paragraph"])
    granularity(output, cases, dense)
    long_views(output, dense)
    dump(
        output,
        "06_检索算法性能与内存/全实验资源.json",
        {
            "process_peak_working_set_bytes": memory_peak(),
            "real_embedding_batches": dense.batches,
            "cached_texts": len(dense.cache),
            "two_gib_deployment": "NEEDS_ENVIRONMENT_TEST",
        },
    )


if __name__ == "__main__":
    main()
