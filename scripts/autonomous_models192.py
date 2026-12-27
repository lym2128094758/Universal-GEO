"""Compare two local generation checkpoints on one frozen six-family source panel."""

import argparse
import json
from collections import Counter
from pathlib import Path
from threading import Event
from time import monotonic

from geo.studio.models8 import QWEN_PIN, LocalChatArtifact, _local_chat_session
from scripts.autonomous_cross_corpus190 import (
    assigned_protocols,
    reconcile_generation_cache,
)
from scripts.evaluate_competition141 import safe_call
from scripts.geo_research_runner import store
from scripts.run_competition139 import grade

# Published LFS content digest for the revision named below.
SECOND_PIN = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"  # pragma: allowlist secret
SECOND_REVISION_PREFIX = "91cad511"
SECOND_MODEL = "Qwen2.5 1.5B Q4_K_M"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def run(cases, weights, out):
    completed = read(out) if out.exists() else {}
    previous = reconcile_generation_cache(cases, completed)
    if previous and previous != {SECOND_PIN}:
        raise ValueError("mixed verification checkpoints")
    pending = [key for key in cases if key not in completed]
    if not pending:
        return completed
    artifact = LocalChatArtifact(weights, SECOND_PIN, SECOND_MODEL)
    with _local_chat_session(
        monotonic() + 1500, Event(), context_size=4096, artifact=artifact
    ) as (client, backend):
        for key in pending:
            entry, protocol, view, prompt, anchor, binding = cases[key]
            response = safe_call(client, prompt, 240, seed=9190)
            completed[key] = {
                "family": entry["family"],
                "sector": entry["sector"],
                "protocol": protocol,
                "context": view,
                "assignment_sha256": binding,
                "backend": backend,
                "raw_model": response,
                "grade": grade(response, view, [anchor]),
            }
            store(out, completed)
            print(len(completed), protocol, response.get("http"), flush=True)
    return completed


def freeze_baseline(cases, earlier):
    if set(cases) != set(earlier):
        raise ValueError("baseline does not cover the frozen cases")
    receipts = {
        key: row | {"assignment_sha256": row.get("assignment_sha256", cases[key][-1])}
        for key, row in earlier.items()
    }
    if reconcile_generation_cache(cases, receipts) != {QWEN_PIN}:
        raise ValueError("baseline generation checkpoint differs from the study")
    return receipts


def counts(records):
    outcomes = {}
    for row in records.values():
        scope = outcomes.setdefault(row["protocol"], Counter())
        evidence = row["grade"]
        scope["calls"] += 1
        scope["http_ok"] += row["raw_model"].get("http") == 200
        scope["parseable"] += evidence["parse_ok"]
        scope["any_literal_quote"] += bool(evidence.get("literal_quotes"))
        scope["target_cited"] += bool(evidence.get("target_cited"))
        scope["strict_exact_answer_and_target_quote"] += bool(
            evidence.get("effective_target_literal")
        )
    return {key: dict(value) for key, value in outcomes.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    parser.add_argument("baseline_receipts", type=Path)
    parser.add_argument("weights", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--aggregate", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cases = assigned_protocols(read(args.design))
    earlier = read(args.baseline_receipts)
    baseline = freeze_baseline(cases, earlier)
    second = run(cases, args.weights, args.out / "second-model-private-local.json")
    differences = Counter(
        f"{baseline[key]['grade']['parse_ok']}/{result['grade']['parse_ok']}"
        for key, result in second.items()
    )
    data = {
        "paired_source_families": len({r[0]["family"] for r in cases.values()}),
        "paired_assignment_count": len(second),
        "baseline_model": "Qwen3 8B Q4_K_M",
        "comparison_model": SECOND_MODEL,
        "comparison_weights_source": "Qwen/Qwen2.5-1.5B-Instruct-GGUF",
        "comparison_publisher_revision_prefix": SECOND_REVISION_PREFIX,
        "comparison_license": "Apache-2.0",
        "baseline_original_prompt_hash_available": all(
            "assignment_sha256" in row for row in earlier.values()
        ),
        "baseline_regraded_under_original_context": counts(baseline),
        "comparison_current_generation": counts(second),
        "parse_pair_counts_old_new": dict(differences),
        "same_frozen_input_evidence_and_context_size": True,
        "independent_model_vendors": False,
        "human_semantic_label_count": 0,
        "external_provider_calls": 0,
        "production_writes": 0,
    }
    store(args.out / "aggregate.json", data)
    if args.aggregate:
        store(args.aggregate, data)
    print(json.dumps(data), flush=True)


if __name__ == "__main__":
    main()
