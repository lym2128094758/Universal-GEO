"""Audit all frozen BUILD-105 assignments used by BUILD-114, and replay G04."""

import argparse
import json
from collections import Counter
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from geo.build_strategy import fingerprint
from geo.studio.api import studio
from scripts.audit_zero_gain116 import frozen_primary, trace
from scripts.retrieval_compare099 import dense_index
from scripts.run_pipeline099 import ARMS, offline_database, write

STAGES = (
    "source_parse",
    "query_understanding",
    "features",
    "recall",
    "dsl",
    "prerequisites",
    "fact_grants",
    "edit_slot",
    "solve",
    "plan",
    "execute",
    "assemble",
    "wp13",
    "semantic_review",
    "retain",
    "split",
    "index",
    "rank",
    "pack",
    "coverage",
    "settle",
)


def replay_g04(db, families):
    """Record present-day diagnostics separately from historical records."""
    receipts = {}
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(route, payload):
            response = client.post(f"/api/{route}", json=payload)
            response.raise_for_status()
            return response.json()

        for family in families:
            name = family["article_id"]
            original = family["original"]
            queries = [row["question"] for row in family["queries"]]
            post("projects", {"name": name})
            post(
                "save",
                {
                    "space": name,
                    "kind": "article",
                    "name": name,
                    "body": {
                        "name": name,
                        "text": original,
                        "format": "markdown",
                        "query": queries[0],
                        "queries": queries,
                        "frozen": [],
                    },
                },
            )
            proposal = post(
                "flow/plan",
                {
                    "space": name,
                    "name": name,
                    "revision": 1,
                    "queries": queries,
                    "strategies": ["STR_CORE_0001", "STR_CORE_0011"],
                    "algorithm": "DOCUMENT_H5",
                    "budget": 3,
                    "mode": "多轮动态优化",
                    "runtime_ms": 6000,
                    "node_budget": 80,
                    "edit_budget": 220,
                },
            )
            run = post(
                "flow/run",
                {
                    "space": name,
                    "plan": proposal["execution_id"],
                    "approve": True,
                },
            )
            if run["publication"]:
                raise ValueError("isolated research replay acquired publication")
            receipts[name] = {
                "diagnosis": proposal["diagnosis"],
                "phase_order": proposal["report"]["operations"],
                "translated_candidates": proposal["actions"],
                "excluded": proposal["excluded"],
                "grants": proposal["evidence"],
                "probe_receipt": proposal["report"],
                "execution": run,
                "original_retained": run["text"] == original,
            }
    return receipts


def stage(status="HISTORICAL_UNKNOWN", **values):
    return {"observation": status} | values


def history(family, query, result, snapshot, delta):
    arm = result["arm"]
    receipt = family["arms"][arm]
    candidate = receipt.get("candidate")
    rule_verdict = receipt.get("independent") or receipt.get("verdict")
    model = arm in ARMS[5:]
    operation_events = result["actual_operations"]
    ledger = dict.fromkeys(STAGES)
    ledger.update(
        {
            "source_parse": stage(
                "INPUT_PRESENT",
                source_sha256=fingerprint(family["original"]),
                scenario_version=family["scenario_version"],
            ),
            "query_understanding": stage(
                "FROZEN_DATASET_LABEL",
                intent=query["intent"],
                answerability=query["answerability"],
            ),
            "execute": stage("ARCHIVED_WORKBENCH_STEPS", operations=operation_events)
            if operation_events
            else stage("MODEL_COMPLETION", finish=receipt.get("finish_reason"))
            if model
            else stage("NO_FORMAL_EXECUTION"),
            "assemble": stage(
                "ARCHIVED_CANDIDATE", candidate_sha256=fingerprint(candidate)
            )
            if candidate is not None
            else stage("NO_CANDIDATE"),
            "wp13": stage(
                "ARCHIVED_RULE_VERDICT",
                verdict=rule_verdict,
                findings=receipt.get("findings", []),
            )
            if candidate is not None
            else stage("NOT_APPLIED"),
            "semantic_review": stage("UNAVAILABLE"),
            "retain": stage(
                "ARCHIVED_AND_RETRIEVAL_SELECTION",
                retained_changed=result["retained_changed"],
                retrieval_view=result["selection"],
                acceptance=receipt.get("accepted_research"),
                model_score=receipt.get("score") if model else None,
            ),
            "split": stage(
                "DETERMINISTIC_REPLAY", passage_count=len(result["paragraphs"])
            ),
            "index": stage("EXACT_SNAPSHOT_REPLAY", index_sha256=snapshot),
            "rank": stage(
                "EXACT_REPLAY",
                first_target_rank=next(
                    (
                        r["rank"]
                        for r in result["ranks"]
                        if r["key"].startswith("target/")
                    ),
                    None,
                ),
            ),
            "pack": stage("EXACT_REPLAY", used_tokens=result["used_tokens"]),
            "coverage": stage(
                "NOT_APPLICABLE" if not result["facts"] else "EXACT_REPLAY",
                value=result["coverage"] if result["facts"] else None,
            ),
            "settle": stage(
                "PAIRED_WITH_ORIGINAL" if delta is not None else "NOT_APPLICABLE",
                delta=delta,
            ),
        }
    )
    if arm == "G04":
        ledger["plan"] = stage(
            "ARCHIVED_NO_RECOMMENDED_STEP", best=receipt["recommended"]
        )
    if model:
        for name in (
            "features",
            "recall",
            "dsl",
            "prerequisites",
            "fact_grants",
            "edit_slot",
            "solve",
            "plan",
        ):
            ledger[name] = stage("NOT_DIRECT_WORKBENCH_STAGE")
    for name, value in ledger.items():
        if value is None:
            ledger[name] = stage()
    if arm == "G00":
        stop = "BASELINE"
    elif candidate is None:
        stop = "NO_FORMAL_CANDIDATE"
    elif rule_verdict != "PASS":
        stop = rule_verdict
    elif result["selection"] == "VERIFIED_UNCHANGED":
        stop = "UNMODIFIED"
    elif model and not receipt["accepted_research"]:
        stop = "CHECKPOINT_NO_POSITIVE_GAIN"
    elif delta is None:
        stop = "NO_ANSWERABLE_GOLD"
    elif delta == 0:
        stop = "COMPLETE_BASELINE" if result["coverage"] == 1 else "NO_COVERAGE_GAIN"
    else:
        stop = "COVERAGE_CHANGED"
    return ledger, stop


def audit(families, frozen, index, snapshot):
    rows = []
    for family in families:
        for query in family["queries"]:
            identity = family["article_id"], query["intent"]
            expected = frozen[identity]
            baseline = expected["G00"]["unique_evidence_coverage"]
            for arm in ARMS:
                observed = trace(family, query, arm, index)
                control = expected[arm]
                stated = bool(observed["facts"])
                coverage = observed["coverage"] if stated else None
                frozen_coverage = control["unique_evidence_coverage"]
                if coverage != (float(frozen_coverage) if frozen_coverage else None):
                    raise ValueError(
                        f"historical coverage changed for {identity} {arm}"
                    )
                if observed["used_tokens"] != int(control["observed_context_tokens"]):
                    raise ValueError(f"historical pack changed for {identity} {arm}")
                delta = (
                    coverage - float(baseline)
                    if coverage is not None and baseline
                    else None
                )
                ledger, stop = history(family, query, observed, snapshot, delta)
                rows.append(
                    {
                        "identity": identity,
                        "arm": arm,
                        "query": query,
                        "diagnosis": stop,
                        "stages": ledger,
                        "replay_details": observed,
                    }
                )
    return rows


def summarize(families, rows, fresh):
    g04 = [r["probe_receipt"] for r in fresh.values()]
    return {
        "work_package": "BUILD-123",
        "cohort": "SYNTHETIC_FROZEN_BUILD105_AS_ANALYZED_BY_BUILD114",
        "families": len(families),
        "queries": sum(len(f["queries"]) for f in families),
        "arm_queries": len(rows),
        "stages": list(STAGES),
        "historical_stage_observability": {
            stage: dict(Counter(r["stages"][stage]["observation"] for r in rows))
            for stage in STAGES
        },
        "historical_arm_summary": {
            arm: {
                "query_diagnostics": dict(
                    Counter(r["diagnosis"] for r in rows if r["arm"] == arm)
                ),
                "article_verdicts": dict(
                    Counter(
                        f["arms"][arm].get("independent")
                        or f["arms"][arm].get("verdict")
                        for f in families
                    )
                ),
                "article_operations": dict(
                    Counter(
                        s["operation"]
                        for f in families
                        for s in f["arms"][arm].get("rounds", [])
                    )
                ),
                "articles_retained_changed": sum(
                    f["original"] != f["arms"][arm]["retained"] for f in families
                ),
            }
            for arm in ARMS
        },
        "new_g04_diagnostics": {
            "source": "CURRENT_ISOLATED_POSTGRES_REPLAY",
            "families": len(fresh),
            "root_candidates": sum(
                len(r["translated_candidates"]) for r in fresh.values()
            ),
            "root_exclusions": dict(
                Counter(
                    reason for r in fresh.values() for reason in r["excluded"].values()
                )
            ),
            "probe_count": sum(r["nodes"] for r in g04),
            "probe_stage_statuses": dict(
                Counter(p["evaluation_status"] for r in g04 for p in r["probes"])
            ),
            "probes_with_higher_score": sum(
                p.get("score") is not None
                and r["incumbent_score"] is not None
                and p["score"] > r["incumbent_score"]
                for r in g04
                for p in r["probes"]
            ),
            "stop_reasons": dict(Counter(r["stop_reason"] for r in g04)),
            "original_retained": sum(r["original_retained"] for r in fresh.values()),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    families = json.loads(
        (args.frozen / "article-runs-private-local.json").read_text(encoding="utf8")
    )
    frozen = frozen_primary(args.frozen / "verified-candidate-retrieval-pairs.csv")
    snapshot = json.loads(
        (args.frozen / "candidate-comparison-summary.json").read_text(encoding="utf8")
    )["dense"]["snapshot_sha256"]
    with offline_database() as db:
        fresh = replay_g04(db, families)
        with closing(dense_index(db, families, verified_candidate=True)) as snapshots:
            for index, receipt in snapshots:
                if receipt["snapshot_sha256"] != snapshot:
                    raise ValueError("frozen index identity diverged")
                rows = audit(families, frozen, index, snapshot)
    write(args.output / "history-21-stages-private-local.json", rows)
    write(args.output / "g04-new-replay-private-local.json", fresh)
    report = summarize(families, rows, fresh)
    write(args.output / "pipeline-trace-build123.json", report)
    print(report["new_g04_diagnostics"])


if __name__ == "__main__":
    main()
