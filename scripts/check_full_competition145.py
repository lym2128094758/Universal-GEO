"""Test actual automatically saved full documents and replay alias-preserving ablation."""

import argparse
import json
from collections import Counter
from pathlib import Path
from threading import Event
from time import monotonic

from geo.build_lab.contracts import REVISION
from geo.build_strategy import fingerprint
from geo.experiments.local_pilot_retrieval import LocalIndex
from geo.experiments.paired_research import Pair, report
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from geo.studio.models8 import _local_chat_session
from scripts.evaluate_competition141 import safe_call
from scripts.run_competition139 import (
    CachedEmbedding,
    fixed_context,
    grade,
    model_prompt,
    passages,
    retrieved,
    terms,
)
from scripts.run_local_patch118 import read_jsonl
from scripts.run_pipeline099 import offline_database, write

# Authored questions are frozen against distinctive source anchors before evaluating.
QUESTIONS = {
    "# border-top-style": [
        (
            "border-top-style 文档的 HTML 示例中，使用 b4 类的单元格显示什么文本？",
            ("dashed",),
        ),
        ("在 border-top-style 文档中，b5 类示例对应的上边框样式是什么？", ("solid",)),
    ],
    "# CSS 盒子对齐": [
        (
            "在 CSS 盒子对齐的网格示例中，哪个属性分配行内轴剩余空间？",
            ("justify-content",),
        ),
        (
            "CSS 盒子对齐的网格示例如何把第一个项目单独置于交叉轴居中？",
            ("align-self", "center"),
        ),
    ],
    "# <sup>：上标元素": [
        (
            "如果抬高文字仅为了外观，HTML 上标元素文档建议改用哪个 CSS 属性？",
            ("vertical-align",),
        ),
        (
            "在 HTML 上标元素的指数用例中，文档推荐用什么标记语言描述更复杂的数学内容？",
            ("MathML",),
        ),
    ],
    "# 后代选择器": [
        ("后代组合器最常采用哪个分隔字符？", ("空格",)),
        (
            "在所给后代选择器例子，嵌套列表 li li 对应什么 list-style-type？",
            ("circle",),
        ),
    ],
}


def job_rows(formal, catalog):
    targets = {r["source_sha256"] for r in formal}
    pool = [
        p
        for p in catalog
        if 600 <= len(p["text"]) <= 3500 and fingerprint(p["text"]) not in targets
    ]
    vocab = {p["id"]: terms(p["text"]) for p in pool}
    for i, case in enumerate(formal):
        title = case["source"].splitlines()[0]
        if title not in QUESTIONS:
            raise ValueError("formal source does not match the frozen reference")
        for j, (query, anchors) in enumerate(QUESTIONS[title]):
            if any(a not in case["source"] for a in anchors):
                raise ValueError("source-backed anchor missing")
            query_terms = terms(query)
            competitors = []
            seen = {fingerprint(case["source"])}
            for peer in sorted(
                pool,
                key=lambda p: (
                    -len(query_terms & vocab[p["id"]]),
                    fingerprint(p["id"]),
                ),
            ):
                if case["family"] == peer["id"] or case["family"] == peer.get("family"):
                    continue
                body = peer["text"]
                content_hash = fingerprint(body)
                if content_hash in seen:
                    continue
                seen.add(content_hash)
                competitors.append(body)
                if len(competitors) == 5:
                    break
            if len(competitors) != 5:
                raise ValueError(
                    "full article comparator requires five complete rivals"
                )
            for arm in ("A0", "A5"):
                body = case["source"] if arm == "A0" else case["runs"]["A5"]["article"]
                data = {
                    "family": case["family"],
                    "question_index": j,
                    "query": query,
                    "spans": anchors,
                    "arm": arm,
                    "changed": body != case["source"],
                }
                yield data | {
                    "protocol": "A",
                    "context": fixed_context(body, competitors, (i + j) % 6),
                }
                yield data | {"protocol": "B", "documents": passages(body, competitors)}


def index_rows(rows):
    root = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    provider = LocalOnnxEmbedding(
        root / "model_quantized.onnx",
        root / "tokenizer.json",
        provider_version=REVISION,
    )
    model = CachedEmbedding(provider)
    fingerprints = {}
    try:
        with offline_database() as db:
            for arm in ("A0", "A5"):
                portion = [r for r in rows if r["protocol"] == "B" and r["arm"] == arm]
                texts = {r["query"] for r in portion}
                texts.update(t for r in portion for t in r["documents"].values())
                with db.begin() as conn:
                    index = LocalIndex(conn, model, texts, storage="vector")
                    fingerprints[arm] = index.snapshot
                    for row in portion:
                        row.update(retrieved(row["query"], row.pop("documents"), index))
    finally:
        provider.close()
    return fingerprints


def retained_alias_ablation(raw):
    for row in raw["rows"]:
        if (row["experiment"], row["arm"], row["size"]) != ("A", "original", 5):
            continue
        yield {
            "family": row["family"],
            "query": row["query"],
            "spans": row["spans"],
            "original": row["grade"],
            "context": [r for r in row["context"] if r["role"] != "target"],
        }


def summarize(rows, ablation, snapshots):
    pairings = {}
    for row in rows:
        pairings.setdefault(
            (row["protocol"], row["family"], row["question_index"]), {}
        )[row["arm"]] = row
    output = {}
    for protocol in ("A", "B"):
        output[protocol] = {}
        for metric in (
            "target_visible",
            "target_cited",
            "effective_target_literal",
            "effective_target_only_literal",
            "answer_anchor",
        ):
            metrics = []
            totals = Counter()
            for (kind, family, q), record in pairings.items():
                if kind != protocol:
                    continue
                baseline, tested = (
                    record[a]["grade"].get(metric) for a in ("A0", "A5")
                )
                status = "VERIFIED_EDIT" if record["A5"]["changed"] else "UNCHANGED"
                metrics.append(
                    Pair(
                        family,
                        str(q),
                        baseline,
                        tested,
                        tested if status == "VERIFIED_EDIT" else None,
                        status,
                        candidate_control=baseline,
                    )
                )
                totals["A0_success"] += bool(baseline)
                totals["A5_success"] += bool(tested)
            output[protocol][metric] = report(metrics, seed=9145, strata=False) | dict(
                totals
            )
    return {
        "independent_full_document_families": len({r["family"] for r in rows}),
        "changed_full_document_families": len(
            {r["family"] for r in rows if r["changed"]}
        ),
        "actual_local_generation_calls": sum("response" in r for r in rows),
        "parse_ok": sum(r.get("grade", {}).get("parse_ok", False) for r in rows),
        "blinded_protocols": output,
        "reindexed_snapshots": snapshots,
        "reference": "autonomously proposed formal article versions and manually authored source-backed questions",
        "ablation": {
            "development_families": len(ablation),
            "same_competing_sources_and_aliases": len(ablation),
            "original_anchor_count": sum(
                r["original"].get("answer_anchor", False) for r in ablation
            ),
            "removed_anchor_count": sum(
                r.get("grade", {}).get("answer_anchor", False) for r in ablation
            ),
            "unparsed_removed": sum(
                not r.get("grade", {}).get("parse_ok", False) for r in ablation
            ),
        },
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--formal", type=Path, required=True)
    p.add_argument("--catalog", type=Path, required=True)
    p.add_argument("--earlier-competition", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--aggregate", type=Path)
    p.add_argument("--stage", choices=("index", "model"), required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    checkpoint = args.out / "prepared-private-local.json"
    if args.stage == "index":
        formal = json.loads(args.formal.read_text(encoding="utf8"))
        rows = list(job_rows(formal, read_jsonl(args.catalog)))
        snapshots = index_rows(rows)
        write(checkpoint, {"rows": rows, "snapshots": snapshots})
        return
    prepared = json.loads(checkpoint.read_text(encoding="utf8"))
    rows = prepared["rows"]
    earlier = json.loads(args.earlier_competition.read_text(encoding="utf8"))
    ablation = list(retained_alias_ablation(earlier))
    raw = args.out / "full-article-results-private-local.json"
    with _local_chat_session(monotonic() + 1500, Event(), context_size=4096) as (
        model,
        backend,
    ):
        for i, row in enumerate(rows + ablation, 1):
            seed = 9139 if i > len(rows) else 9141
            row["response"] = safe_call(
                model, model_prompt(row["query"], row["context"]), 300, seed=seed
            )
            row["grade"] = grade(row["response"], row["context"], row["spans"])
            if i % 4 == 0 or i == len(rows) + len(ablation):
                write(raw, {"rows": rows, "ablation": ablation, "backend": backend})
                print(
                    f"Evaluated {i}/{len(rows) + len(ablation)} full-document/ablation calls",
                    flush=True,
                )
    result = summarize(rows, ablation, prepared["snapshots"])
    write(args.out / "aggregate.json", result)
    if args.aggregate:
        write(
            args.aggregate,
            result
            | {
                "reindexed_snapshots": {
                    key: value[:7] for key, value in prepared["snapshots"].items()
                },
            },
        )


if __name__ == "__main__":
    main()
