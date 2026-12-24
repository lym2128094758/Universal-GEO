"""Reproduce WP13 holds and freeze mappings without resuming a remote experiment."""

import argparse
import json
from collections import Counter
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

from geo.application.article_diagnosis import DiagnosisConfig
from geo.application.continuation import _advance_ranges, _freeze_inputs, _frozen_ir
from geo.application.verify_candidate import open_evidence_diagnostics
from geo.build_audit import DEFAULT, cases, child, digest, read, sources
from geo.build_audit.__main__ import save
from geo.build_verify.benchmark import evaluate, pairs
from geo.document_processing.frozen_blocks import freeze_blocks
from geo.verification.document_integrity import verify_document


def freeze_check(spec, execution, plan):
    before = spec["source"].encode()
    after = execution["text"].encode()
    receipt = execution["receipt"]
    version = SimpleNamespace(
        tenant_id=UUID(int=0), version_id=UUID(receipt["article_version_id"])
    )
    integrity = verify_document(
        before,
        after,
        _frozen_ir(before, version),
        plan,
        receipt["patches"],
        UUID(receipt["run_id"]),
    )
    if (
        integrity.codes
        or not integrity.frozen_intact
        or digest(after) != receipt["generated_sha256"]
    ):
        raise ValueError(f"Independent integrity check failed {integrity.codes}")
    version.version_id = UUID(receipt["candidate_version_id"])
    ranges = _advance_ranges(before, after, set(), plan["blocks"], receipt["patches"])
    ir = _frozen_ir(after, version)
    counts = Counter(b.content_sha256 for b in ir.blocks)
    unresolved = {r[2] for r in ranges if counts[r[2]] != 1}
    locks = _freeze_inputs(after, version, ranges)
    config = DiagnosisConfig(parser_version="wp08-ir-3", freezes=locks)
    mask = freeze_blocks(
        ir,
        {ir.blocks[item.block_index].block_id: item.reason for item in config.freezes},
        datetime.now(UTC),
    )
    if any(
        not any(f.byte_start <= lo and hi <= f.byte_end for f in mask)
        for lo, hi, _, _ in ranges
    ):
        raise ValueError("New mask fails to protect all historical bytes")
    return {
        "old_unresolved_digests": len(unresolved),
        "protected_ranges": len(ranges),
        "disjoint_locks": len(mask),
        "integrity": "MATCH",
        "mask_covers_original": True,
    }


def historical(hotfix):
    checks = []
    reviews = []
    for row, spec, record in cases(hotfix):
        if row["arm"] != "D":
            continue
        item = record["arms"]["D"]
        key = {k: row[k] for k in ("family", "query")}
        if row["reason"] == "CONTINUATION_FROZEN_RANGE_UNRESOLVED":
            execution = item.get("execution")
            if execution is None:
                path = child(sources(hotfix)["002"], row["family"], row["query"])
                (archived,) = path.glob("execution-*.json")
                execution = read(archived)
            checks.append(
                key
                | {"complete_D": row["raw_complete"]}
                | freeze_check(spec, execution, record["offer"]["plan"])
            )
        if row["status"] != "REVIEW_REQUIRED":
            continue
        execution = item["execution"]
        report = execution["verification"]
        shadow = report["validators"]["independent_shadow"]
        claims = {digest(f["claim"]): f["claim"] for f in spec["facts"]}
        refs = record["offer"]["plan"]["fact_refs"]
        approved = {
            ref: claims[f["evidence_sha256"]]
            for ref, f in refs.items()
            if f["evidence_sha256"] in claims
        }
        details = open_evidence_diagnostics(shadow, approved)
        reasons = details["reasons"]
        diagnosis = (
            "AUTHORIZATION_UNRESOLVED"
            if set(refs) - set(approved)
            else "FREEZE_ERROR"
            if not report["frozen_blocks_intact"]
            else "NUMERIC_ERROR_SIGNAL"
            if shadow["explicit_numeric_conflict"]
            else "EQUIVALENCE_HINT"
            if reasons == ["REORDER_REVIEW_ONLY"]
            else "RULE_COVERAGE_HEADING"
            if reasons == ["HEADING_UNBOUND"]
            else "UNSUPPORTED_EXPRESSION"
            if "UNSUPPORTED_EXPRESSION" in reasons
            else "EVIDENCE_UNRESOLVED"
        )
        reviews.append(
            key
            | {
                "operations": "|".join(
                    p["operation_id"] for p in execution["receipt"]["patches"]
                ),
                "historical_codes": "|".join(
                    c for i in report["root_causes"] for c in i["codes"]
                ),
                "diagnosis": diagnosis,
                "reasons": "|".join(reasons),
                "unsupported": len(shadow["unsupported_candidate_claims"]),
                "missing": len(shadow["missing_source_claims"]),
                "unbound_heading": len(shadow["unbound_heading_review"]),
                "evidence_refs": len(approved),
                "aligned_claims": sum(
                    bool(item["evidence"]) for item in shadow["alignments"]
                ),
                "review_hints": len(details["review_hints"]),
                "parse_error": "UNKNOWN",
                "factual_truth": "UNKNOWN",
                "final_review": "PENDING_HUMAN",
            }
        )
    return checks, reviews


def environment():
    info = {}
    for key in ("onnxruntime", "tokenizers", "numpy", "torch", "transformers"):
        try:
            info[key] = version(key)
        except PackageNotFoundError:
            info[key] = None
    roots = [
        Path.home() / ".cache" / name
        for name in ("huggingface/hub", "modelscope/hub", "torch/hub")
    ]
    info["cache_roots"] = [str(p.relative_to(Path.home())) for p in roots if p.is_dir()]
    folders = [
        p for root in roots if root.is_dir() for p in root.glob("*") if p.is_dir()
    ]
    info["nli_or_reranker_candidates"] = [
        p.name
        for p in folders
        if any(tag in p.name.lower() for tag in ("rerank", "nli", "entail"))
    ]
    info["nli"] = "NOT_RUN"
    info["embedding"] = "UNAVAILABLE"
    for model in roots[0].glob(
        "models--gpahal--bge-m3-onnx-int8/snapshots/*/model_quantized.onnx"
    ):
        if not info["onnxruntime"] or not info["tokenizers"]:
            break
        from geo.infrastructure.llm.local_models import LocalOnnxEmbedding

        encoder = LocalOnnxEmbedding(
            model, model.with_name("tokenizer.json"), provider_version=model.parent.name
        )
        vectors = encoder.embed_texts(
            ["课程仅限成年人。", "课程只招收成人。", "木箱只用于储藏书籍。"]
        )
        info.update(
            embedding="BGE_M3_LOCAL_ONNX",
            revision=model.parent.name,
            dimension=len(vectors[0]),
            descriptive_cosines=[
                sum(a * b for a, b in zip(vectors[0], other, strict=True))
                for other in vectors[1:]
            ],
        )
        encoder.close()
        break
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hotfix", type=Path, default=DEFAULT)
    parser.add_argument(
        "--output", type=Path, default=DEFAULT.parent / "GEO-SYSTEM-BUILD-001/07_核验"
    )
    args = parser.parse_args()
    root = args.output.resolve()
    if any(
        root.is_relative_to((args.hotfix.parent / name).resolve())
        for name in (args.hotfix.name, "GEO-MODEL-002-R1", "GEO-MODEL-002-R2")
    ):
        raise ValueError("Historical evidence is read-only")
    root.mkdir(exist_ok=True, parents=True)
    checks, reviews = historical(args.hotfix)
    save(root / "freeze.csv", checks)
    save(root / "review.csv", reviews)
    rows, counts = evaluate()
    save(root / "synthetic.csv", rows)
    (root / "synthetic.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in pairs()),
        encoding="utf-8",
    )
    summary = {
        "historical_freezes": len(checks),
        "old_unresolved": sum(x["old_unresolved_digests"] > 0 for x in checks),
        "new_masks": sum(x["mask_covers_original"] for x in checks),
        "review_diagnoses": Counter(row["diagnosis"] for row in reviews),
        "synthetic": counts,
        "environment": environment(),
    }
    (root / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
