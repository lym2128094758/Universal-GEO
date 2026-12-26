"""Bind factual edit, retrieval and prose-generation evidence into a shadow-only ledger."""

import argparse
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from geo.build_learning.warehouse import build_snapshot, checksum, training_rows
from geo.build_lifecycle import apply_event, profiles
from geo.build_strategy import fingerprint
from scripts.run_pipeline099 import write

POLICY = "DETERMINISTIC_SPLIT"
PRODUCER = "BUILD-118/119"
SPACE = "GEO_REAL_PUBLIC_RESEARCH"


def canonical_cases(edits, retrieval, generated):
    by_key = {}
    for row in retrieval:
        if row["method"] == "rrf" and row["budget"] == 256:
            key = row["query_id"], row["arm"]
            if key in by_key:
                raise ValueError("duplicate retrieval assignment")
            by_key[key] = row
    records = []
    for case in edits:
        query = case["query_id"]
        original, candidate = case["source"], case["runs"][POLICY]["candidate"]
        if fingerprint(original) != case["source_sha256"]:
            raise ValueError("source changed")
        if fingerprint(candidate) != case["runs"][POLICY]["candidate_sha256"]:
            raise ValueError("candidate changed")
        left, right = by_key[query, "NO_OP"], by_key[query, POLICY]
        if len({left["family"], right["family"], case["family"]}) != 1:
            raise ValueError("family changed during experiment")
        if left["coverage"] is None or right["coverage"] is None:
            raise ValueError("frozen primary receipt is incomplete")
        fact_check = case["runs"][POLICY]["verdict"]
        if candidate == original or fact_check != "PASS":
            raise ValueError(
                "local retrieval evidence is not backed by the claimed edit"
            )
        runs = [r for r in generated if r["query_id"] == query]
        if any(row["family"] != case["family"] for row in runs):
            raise ValueError("unmatched generation family")
        if runs and candidate != case["runs"]["QWEN_BOUNDARY"]["candidate"]:
            raise ValueError("generation evaluation used a different final version")
        versions = {
            "article_sha256": fingerprint(original),
            "query_sha256": fingerprint(case["query"]),
            "plan_input_sha256": checksum(case["options"]),
            "candidate_sha256": fingerprint(candidate),
            "verification_receipt_sha256": checksum(case["runs"][POLICY]),
            "retrieval_receipt_sha256": checksum([left, right]),
            "generation_receipt_sha256": checksum(runs),
        }
        scoped = {
            "family": case["family"],
            "eligible_research_actions": [x["id"] for x in case["options"]] + ["NO_OP"],
            "selected_action": case["options"][0]["id"],
            "selection_mechanism": "deterministic_rule",
            "propensity": None,
            "authorization": {
                "source_license": "CC-BY-SA-4.0",
                "customer_consent": None,
            },
            "patch": case["runs"][POLICY]["patches"],
            "verify_verdict": fact_check,
            "query_id": query,
            "scope": {
                "platform": "ISOLATED_OFFLINE",
                "industry": None,
                "intent_label": None,
                "generation_model": "Qwen3 8B Q4_K_M",
                "retrieval": "BGE-M3+BM25/RRF",
                "dataset": "CMRC 2018",
            },
            "evidence_level": "LOCAL_PROXY",
            "observed_coverage": [left["coverage"], right["coverage"]],
            "associated_generation_count": len(runs),
            "gain": right["coverage"] - left["coverage"],
            "formal_strategy_lifecycle_id": None,
            "human_approved": False,
            "formal_training_eligible": False,
        } | versions
        records.append(scoped)
    return records


def check_training_access(records, replayed_at):
    """Use the existing production-eligibility guards; public reuse is not client consent."""
    rows = [
        {
            "id": row["query_id"],
            "space": SPACE,
            "source_id": row["article_sha256"],
            "source_version": row["article_sha256"],
            "root_family_id": row["family"],
            "origin": "PUBLIC_RESEARCH",
            "reward_kind": "LOCAL_PROXY",
            "reward": row["gain"],
            "selected_action": row["selected_action"],
            "mechanism": row["selection_mechanism"],
            "exploration_prob": row["propensity"],
            "self_origin_flag": False,
            "consent_allow_training": False,
            "use_for_training": False,
            "human_approved": False,
        }
        for row in records
    ]
    snapshot = build_snapshot(
        rows,
        space=SPACE,
        train_until="2026-12-24T00:00:00+00:00",
        dev_until="2026-12-25T00:00:00+00:00",
        as_of=replayed_at,
    )
    try:
        training_rows(snapshot, "LOCAL_PROXY")
    except ValueError as exc:
        if str(exc) != "Empty or mixed feature snapshot":
            raise
    else:
        raise ValueError("public descriptive results entered a formal training extract")
    return snapshot["quality"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edits", type=Path)
    parser.add_argument("retrieval", type=Path)
    parser.add_argument("generated", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    edits, retrieval, generated = [
        json.loads(p.read_text(encoding="utf8"))
        for p in (args.edits, args.retrieval, args.generated)
    ]
    records = canonical_cases(edits, retrieval, generated)
    replayed_at = datetime.now(UTC).isoformat()
    quality = check_training_access(records, replayed_at)
    status_counts = dict(Counter(p["status"] for p in profiles(at=replayed_at)))
    local_profile = next(
        p for p in profiles(at=replayed_at) if p["strategy_id"] == "STR_CORE_0001"
    )
    alert = apply_event(
        local_profile,
        {
            "type": "scan",
            "at": replayed_at,
            "platform_unavailable": True,
        },
    )
    write(args.output / "paired-feedback-private-local.json", records)
    write(
        args.output / "feedback-build130.json",
        {
            "work_package": "BUILD-130",
            "upstream": PRODUCER,
            "paired_descriptive_ledger_records": len(records),
            "replayed_at": replayed_at,
            "unique_families": len({r["family"] for r in records}),
            "linked_generation_runs": sum(
                r["associated_generation_count"] for r in records
            ),
            "positive_equal_negative": [
                sum(r["gain"] == d for r in records) for d in (1, 0, -1)
            ],
            "state_distribution_existing_registry": status_counts,
            "test_drift_eligibility": "INSUFFICIENT_INDEPENDENT_REAL_FAMILIES",
            "policy_projection_alerts": alert["alerts"],
            "training_snapshot_quality": quality,
            "propensity_identified": False,
            "trained_models": 0,
            "formal_weights_changed": False,
        },
    )


if __name__ == "__main__":
    main()
