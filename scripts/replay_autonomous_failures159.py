"""Replay the first observed stopping gate without promoting historical candidates."""

import argparse
import json
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.build_verify.semantic_edit import fresh_prose
from scripts.run_pipeline099 import write


def first_stop(row):
    if row.get("candidate") is None:
        return {
            "MODEL_NO_EDIT": "MODEL_RETURNED_NO_CHANGE",
            "OUTSIDE_EDIT_CONTRACT": "OUTPUT_OUTSIDE_PATCH_CONTRACT",
            "MODEL_UNUSABLE": "MODEL_OUTPUT_NOT_USABLE",
        }.get(row["status"], row["status"])
    adjudication = row.get("adjudication") or {}
    if (adjudication.get("wp13") or {}).get("status") == "BLOCKED":
        return "BASE_WP13_HARD_BLOCK"
    if adjudication.get("guard_findings"):
        return "ADDITIONAL_LOCAL_FACT_GUARD"
    return "INDEPENDENT_SEMANTIC_CONFIRMATION_REQUIRED"


def replay(row, source, query):
    patch = row["patch"]
    a = len(source.encode()[: patch["original_byte_start"]].decode())
    b = len(source.encode()[: patch["original_byte_end"]].decode())
    if source[a:b] != patch["before"]:
        raise ValueError("historical WP12 patch no longer matches original source")
    candidate = source[:a] + patch["after"] + source[b:]
    if candidate != row["candidate"]:
        raise ValueError("historical WP12 patch does not reconstruct the candidate")
    return fresh_prose(source, candidate, patch["after"], a, b, queries=[query])


def audit(panels):
    semantic, ordinary = [], []
    for path in panels:
        for case in json.loads(path.read_text(encoding="utf8")):
            source, query = case["source"], case["query"]
            arms = case["arms"]
            row = arms["E"]
            if row.get("model_calls"):
                base = row.get("adjudication") or {}
                reverified = replay(row, source, query) if row.get("patch") else None
                wp13_old = base.get("wp13") or {}
                codes = sorted({f["code"] for f in wp13_old.get("findings", [])})
                semantic.append(
                    {
                        "case": case["case_id"],
                        "source_sha256": fingerprint(source),
                        "prompt": row["prompt"],
                        "raw_response": row.get("raw_model_response"),
                        "candidate": row.get("candidate"),
                        "original": source,
                        "bounds": (row.get("patch") or {}).get("amount"),
                        "query": query,
                        "first_stop": first_stop(row),
                        "primary_gates": codes,
                        "additional_guards": base.get("guard_findings", []),
                        "model_elapsed_ms": row.get("elapsed_ms"),
                        "replayed": reverified["status"] if reverified else None,
                        "historical": row["status"],
                        "human_correctness_label": None,
                        "candidate_retrieval": row.get("candidate_retrieval"),
                        "original_retrieval": arms["A"].get("retrieval"),
                    }
                )
            if (_ordinary := arms.get("B")) and _ordinary.get("candidate"):
                candidate = _ordinary["candidate"]
                checked = verify(source, candidate, queries=[query])
                ordinary.append(
                    {
                        "case": case["case_id"],
                        "status": checked["status"],
                        "historical_status": _ordinary["status"],
                        "findings": checked["findings"],
                        "source": source,
                        "candidate": candidate,
                        "query": query,
                        "prompt": _ordinary["prompt"],
                        "model_receipt": _ordinary["response"],
                        "human_correctness_label": None,
                    }
                )
    return semantic, ordinary


def summarize(semantic, ordinary):
    return {
        "semantic_model_calls": len(semantic),
        "semantic_reconstructed_writes": sum(
            r["replayed"] is not None for r in semantic
        ),
        "semantic_wp13_result_replay_match": sum(
            r["replayed"] == r["historical"] for r in semantic
        ),
        "first_stop": dict(Counter(r["first_stop"] for r in semantic)),
        "primary_gate_document_counts": dict(
            Counter(code for row in semantic for code in row["primary_gates"])
        ),
        "local_guard_document_counts": dict(
            Counter(code for row in semantic for code in row["additional_guards"])
        ),
        "ordinary_model_document_pairs": len(ordinary),
        "ordinary_replay_match": sum(
            row["status"] == row["historical_status"] for row in ordinary
        ),
        "ordinary_result": dict(Counter(r["status"] for r in ordinary)),
        "independently_adjudicated_semantic_equivalence": None,
        "historical_approved_semantic_candidates": 0,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--excerpt", type=Path, required=True)
    p.add_argument("--full", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    semantic, ordinary = audit((args.excerpt, args.full))
    result = summarize(semantic, ordinary)
    write(
        args.out / "first-failure-private-local.json",
        {"semantic": semantic, "ordinary": ordinary},
    )
    write(args.out / "aggregate.json", result)
    if args.aggregate:
        write(args.aggregate, result)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
