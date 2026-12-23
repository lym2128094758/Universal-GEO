"""Fixed-query counterfactual audit of the historical joint candidate."""

import argparse
import json
from pathlib import Path

from audit_exec001_r1_attribution import POLICY, witness_spans
from run_geo_exp002 import isolated

from geo.document_processing.knowledge_chunking import slice_document
from geo.experiments.context_packing import Packing, Passage, pack
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.experiments.provenance import digest
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding


def apply_patches(raw: bytes, patches: list[dict]) -> bytes:
    for p in sorted(patches, key=lambda x: x["original_byte_start"], reverse=True):
        start, end = p["original_byte_start"], p["original_byte_end"]
        if raw[start:end] != p["before"].encode():
            raise ValueError("Stale historical patch coordinates")
        raw = raw[:start] + p["after"].encode() + raw[end:]
    return raw


def study(result, model):
    raw = result["diff"]["before"].encode()
    patches = result["receipt"]["patches"]
    variants = {
        "ORIGINAL": raw.decode(),
        "SUMMARY_ONLY": apply_patches(
            raw, [p for p in patches if p["operation_id"] == "OP_02B"]
        ).decode(),
        "CONDITION_ONLY": apply_patches(
            raw, [p for p in patches if p["operation_id"] == "OP_06B"]
        ).decode(),
        "JOINT": apply_patches(raw, patches).decode(),
    }
    assert variants["JOINT"] == result["diff"]["after"]
    fixed = result["fixed_competition"]
    query = result["query"]
    pools = {
        name: {
            f"{doc}/{c.chunk_index}": c.chunk_text
            for doc, body in ({"target": article} | fixed).items()
            for c in slice_document(body, POLICY)
        }
        for name, article in variants.items()
    }
    all_text = {query} | {body for pool in pools.values() for body in pool.values()}
    with isolated() as db:
        index = LocalIndex(db, model, all_text, storage="vector")
        data = {}
        for name, pool in pools.items():
            ordering = rank(query, pool, index)["rrf"]
            passages = []
            for row in ordering:
                key, text = row["key"], pool[row["key"]]
                target = key.startswith("target/")
                facts, qualifiers = (
                    witness_spans(text, result["frozen_references"])
                    if target
                    else ((), ())
                )
                passages.append(
                    Passage(
                        key,
                        text,
                        facts,
                        qualifiers,
                        "target" if target else "competitor",
                    )
                )
            data[name] = {
                "characters": len(variants[name]),
                "number_of_target_chunks": sum(k.startswith("target/") for k in pool),
                "first_ranked_chunk": passages[0].id,
                "rank": ordering,
                "results": [
                    pack(passages, b, p) for b in (120, 256, 512, 1024) for p in Packing
                ],
                "full_source": variants[name],
            }
    return {
        "query": query,
        "frozen_reference": result["frozen_references"],
        "fixed_competition": fixed,
        "historical_preregistration_sha256": result["studies"]["E3"][
            "preregistration_sha256"
        ],
        "predeclared_counterfactual": [
            "ORIGINAL",
            "SUMMARY_ONLY",
            "CONDITION_ONLY",
            "JOINT",
        ],
        "configuration_sha256": digest(
            {
                "query": query,
                "pool": fixed,
                "model": model.provider_version,
                "chunk": POLICY.version,
            }
        ),
        "model_revision": model.provider_version,
        "reranking_or_generation": "NOT_RUN",
        "variants": data,
    }


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("historical_result", type=Path)
    cmd.add_argument("model", type=Path)
    cmd.add_argument("output", type=Path)
    args = cmd.parse_args()
    model = LocalOnnxEmbedding(
        args.model / "model_quantized.onnx",
        args.model / "tokenizer.json",
        provider_version=args.model.name,
    )
    result = study(json.loads(args.historical_result.read_text(encoding="utf8")), model)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
