"""Measure paired local retrieval and budget policies on actual retained versions."""

import argparse
import json
import os
from hashlib import file_digest
from pathlib import Path
from time import perf_counter
from uuid import UUID

from sqlalchemy import create_engine
from tokenizers import Tokenizer

from geo.decision.plan002_state import load_context, measure, slices
from geo.document_processing.ir import parse_document
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding

MODES = ("fixed", "overlap", "structure")
BUDGETS = (120, 256, 512, 1024, 2048)


def prepare(row, model_tokenizer):
    def offsets(text):
        return model_tokenizer.encode(text, add_special_tokens=False).offsets

    versions = [("original", row["source"])]
    for observation in row["rounds"]:
        if outcome := observation.get("execution"):
            versions.append(
                (f"candidate-{observation['round']}", outcome["diff"]["after"])
            )
        elif (outcome := observation.get("result")) and outcome["can_continue"]:
            versions.append((f"candidate-{outcome['round_index']}", outcome["text"]))
    for name, raw in versions:
        ir = parse_document(
            raw.encode(),
            "markdown",
            version_id=UUID(int=1),
            tenant_id=UUID(int=1),
            source_uri="SYNTHETIC:PLAN002",
            parser_version="wp08-ir-3",
        )
        for mode in MODES:
            chunks = slices(raw, ir, offsets, mode)
            docs = {str(i): raw[c.start : c.end] for i, c in enumerate(chunks)}
            yield name, raw, ir, mode, chunks, docs, offsets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cohort", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--continuation", action="store_true", help="Evaluate the new business cohort."
    )
    args = parser.parse_args()
    data = [
        json.loads(p.read_text(encoding="utf8"))
        for p in sorted(args.cohort.glob("*.json"))
        if p.stem != "汇总"
    ]
    assert len(data) >= 6
    tokenizer_path = args.model / "tokenizer.json"
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    with tokenizer_path.open("rb") as stream:
        tokenizer_hash = file_digest(stream, "sha256").hexdigest()
    provider = LocalOnnxEmbedding(
        args.model / "model_quantized.onnx",
        tokenizer_path,
        provider_version=args.model.name,
        max_length=128,
    )
    engine = create_engine(os.environ["GEO_TEST_ADMIN_DATABASE_URL"])
    args.output.mkdir(parents=True, exist_ok=True)
    cohort = (
        [row for row in data if row.get("type") in ("B", "C")]
        if args.continuation
        else [
            row
            for row in data
            if row["id"]
            in {
                "education-short",
                "electronics-medium",
                "industry-long",
                "software-short",
                "service-medium",
                "tourism-long",
            }
        ]
    )
    for row in cohort:
        start = perf_counter()
        prepared = list(prepare(row, tokenizer))
        domain_competition = {
            "peer": "邻近的另一机构设置自助服务台。开放时间与人工窗口分别登记。",
            "notice": "本通知仅说明例行巡检时段，不接受办理申请。",
        }
        corpus = {row["query"], *domain_competition.values()}
        corpus.update(v for *_, docs, _ in prepared for v in docs.values())
        observations = []
        with engine.begin() as db:
            db.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
            index = LocalIndex(db, provider, corpus, storage="vector")
            for version, raw, ir, mode, chunks, docs, offsets in prepared:
                ranks = rank(row["query"], docs | domain_competition, index)
                for method, ranked in ranks.items():
                    order = [
                        chunks[int(hit["key"])]
                        for hit in ranked
                        if hit["key"].isdigit()
                    ]
                    for budget in BUDGETS:
                        for loader in ("prefix", "skip", "sentence"):
                            selected = load_context(raw, order, offsets, budget, loader)
                            observed = measure(raw, ir, tuple(row["facets"]), selected)
                            observations.append(
                                {
                                    "version": version,
                                    "mode": mode,
                                    "ranker": method,
                                    "tokens": budget,
                                    "load": loader,
                                    "query_coverage": observed["query_coverage"],
                                    "context_coverage": observed["context_coverage"],
                                    "all_facets_visible": observed[
                                        "all_facets_visible"
                                    ],
                                    "duplicate_claim_ratio": observed[
                                        "duplicate_claim_ratio"
                                    ],
                                    "loaded_positions_chars": observed[
                                        "loaded_positions_chars"
                                    ],
                                    "first_context_rank": observed[
                                        "first_context_rank"
                                    ],
                                    "ranking": ranked
                                    if budget == 120 and loader == "prefix"
                                    else None,
                                }
                            )
        (args.output / f"{row['id']}.json").write_text(
            json.dumps(
                {
                    "id": row["id"],
                    "model_revision": provider.provider_version,
                    "tokenizer_sha256": tokenizer_hash,
                    "elapsed_s": perf_counter() - start,
                    "embedding_s": index.embedding_seconds,
                    "embedding_truncation": 128,
                    "pgvector_snapshot": index.snapshot,
                    "rows": observations,
                },
                ensure_ascii=False,
            ),
            encoding="utf8",
        )
    provider.close()
    engine.dispose()


if __name__ == "__main__":
    main()
