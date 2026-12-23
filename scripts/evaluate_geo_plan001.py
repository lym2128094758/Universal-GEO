"""Evaluate fixed-budget retrieval after shadow planning without feeding ranks into planning."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from audit_exec001_r1_attribution import POLICY
from run_geo_exp002 import isolated
from study_geo_plan001 import PREREG

from geo.document_processing.knowledge_chunking import slice_document
from geo.experiments.context_packing import Packing, Passage, Span, pack
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding

QUERY = "周末实践班提供哪些课堂支持，报名和补练有什么要求？"
COMPETITION = {
    "peer": "松湾工坊周末只办理服装改样，不安排示范教学。领取纸样前应按接待员公布的时段预约。",
    "timetable": "青渠社区课堂开放周末练习预约。换期需要确认本区登记材料，课程日程不包含作业点评。",
    "comparison": "两所夜校的课程安排有所不同。白禾夜校提供课前器材说明和自习工位，青岭夜校接受缺课后的预约补做。",
    "noise": "课堂支持标签也出现在灯具校准档案，指设备储存位置和调整流程。本说明不涉及授课。",
}
EXPECTED = {
    "application": "柏盏夜校仅向已完成基础登记的本街道居民开放周末实践班。",
    "teaching": "柏盏夜校提供教师示范、分组演练与课后作业点评。",
    "make_up": "柏盏夜校只为在册学员提供补练预约，不含缺席课程的录像。",
}


def evaluate(artifact, model: LocalOnnxEmbedding) -> dict:
    shadow = artifact["shadow"]
    study = {
        "query": QUERY,
        "competition": COMPETITION,
        "necessary_fact_strings": EXPECTED,
        "definition": PREREG["posthoc_primary"],
        "budgets": PREREG["budgets"],
        "packing": [p.value for p in Packing],
        "chunk_policy": POLICY.version,
    }
    fixed = json.dumps(study, ensure_ascii=False, sort_keys=True)
    assert artifact["synthetic"] and artifact["wp13"]["deterministic_status"] == "PASS"
    variants = {
        "original": artifact["diff"]["before"],
        "verified_replay": next(
            s["content"]
            for s in shadow["history"]
            if s["content"] == artifact["diff"]["after"]
        ),
    }
    assert any(all(e in doc for e in EXPECTED.values()) for doc in variants.values())
    pools = {
        name: {
            f"{key}/{chunk.chunk_index}": chunk.chunk_text
            for key, body in (COMPETITION | {"target": source}).items()
            for chunk in slice_document(body, POLICY)
        }
        for name, source in variants.items()
    }
    time = perf_counter()
    rows = {}
    with isolated() as db:
        index = LocalIndex(
            db,
            model,
            {QUERY} | {body for pool in pools.values() for body in pool.values()},
            storage="vector",
        )
        for version, pool in pools.items():
            ranks = rank(QUERY, pool, index)
            ranked_passages = []
            for item in ranks["rrf"]:
                key = item["key"]
                body = pool[key]
                is_target = key.startswith("target/")
                facts = tuple(
                    Span(
                        name,
                        len(body[:pos].encode()),
                        len(body[: pos + len(expected)].encode()),
                    )
                    for name, expected in EXPECTED.items()
                    if (pos := body.find(expected)) >= 0 and is_target
                )
                ranked_passages.append(
                    Passage(
                        id=key,
                        text=body,
                        facts=facts,
                        role="target" if is_target else "competitor",
                    )
                )
            rows[version] = {
                "model_rankings": ranks,
                "stable_text_fingerprints": {
                    k: sha256(doc.encode()).hexdigest() for k, doc in pool.items()
                },
                "packing": [
                    pack(ranked_passages, budget, policy)
                    for budget in PREREG["budgets"]
                    for policy in Packing
                ],
            }
    return {
        "evaluation_config": study,
        "config_sha256": sha256(fixed.encode()).hexdigest(),
        "retrieval_model_version": model.provider_version,
        "elapsed_seconds": perf_counter() - time,
        "provenance": "OFFLINE_LOCAL_SYNTHETIC_INPUT",
        "rerank": "NOT_RUN",
        "generation": "NOT_RUN",
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inspected_fixture", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    model = LocalOnnxEmbedding(
        args.model / "model_quantized.onnx",
        args.model / "tokenizer.json",
        provider_version=args.model.name,
    )
    value = evaluate(
        json.loads(args.inspected_fixture.read_text(encoding="utf-8")), model
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8"
    )
