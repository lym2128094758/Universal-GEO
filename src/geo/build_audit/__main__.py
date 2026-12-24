"""Replay read-only historical evidence. The output contains hashes and diagnostics only."""

import argparse
import csv
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from geo.build_audit import DEFAULT, cases, digest, public, replay_response
from geo.build_audit.ledger import aggregate, cost, manifest, reconcile
from geo.verification.evidence_alignment import compare_evidence
from geo.verification.independent_shadow import Evidence


def save(path, entries):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=entries[0].keys())
        writer.writeheader()
        writer.writerows(entries)


def e_reason(rounds):
    if not rounds:
        return "FIRST_ROUND_FAILED"
    end = rounds[-1]
    if end.get("offers") and all(
        row.get("error") == "CONTINUATION_FROZEN_RANGE_UNRESOLVED"
        for row in end["offers"]
    ):
        return "ALL_PROFILES_FROZEN_UNRESOLVED"
    if "outcome" not in end:
        return end.get("reason", end.get("status", "NO_OUTCOME"))
    if not end["outcome"]["can_continue"]:
        return "VERIFICATION_HOLD"
    if end["score"]["net"] is None:
        return "UNKNOWN_NET"
    if end["score"]["net"] <= end["prior_best_net"]:
        return "NO_NET_IMPROVEMENT"
    return "OTHER"


def checked_drafts(hotfix, calls, visible):
    drafts = []
    dynamic = []
    for row, spec, record in cases(hotfix):
        arm = row["arm"]
        if arm == "E":
            rounds = record["arms"]["E"].get("rounds", [])
            first = next((s["score"] for s in rounds if "score" in s), {})
            dynamic.append(
                {
                    "family": row["family"],
                    "query": row["query"],
                    "reason": e_reason(rounds),
                    "model_edits_after_first": sum(
                        "outcome" in s and s["round"] > 1 for s in rounds
                    ),
                    "replan_count": sum(s["round"] > 1 for s in rounds),
                    "first_net_at_run": first.get("net"),
                    "report_raw_net": row["raw_independent_net"],
                    "positive_report": bool(row["raw_independent_net"])
                    and float(row["raw_independent_net"]) > 0,
                    "retained_original": row["retained_original"] == "True",
                }
            )
            continue
        if row["raw_complete"] != "True":
            continue
        item = public(row, spec, record)
        case = record["arms"][arm]
        source = item["original"]
        receipt = case.get("execution", {}).get("receipt")
        trace = receipt["trace_id"] if receipt else case["trace_id"]
        if receipt:
            raw = replay_response(source, visible[trace], receipt)
        else:
            (raw,) = visible[trace]
        if raw != item["raw"]:
            raise ValueError("Response replay disagrees with stored candidate")
        related = [x for x in calls if x["trace"] == trace]
        approved = {digest(x["claim"]): x["claim"] for x in spec["facts"]}
        evidence = []
        for ident, ref in (
            record.get("offer", {}).get("plan", {}).get("fact_refs", {}).items()
        ):
            if ref["evidence_sha256"] in approved:
                evidence.append(
                    Evidence(
                        approved[ref["evidence_sha256"]].encode(),
                        ident,
                        True,
                        datetime.fromisoformat(ref["valid_from"]),
                        datetime.fromisoformat(ref["valid_to"])
                        if ref["valid_to"]
                        else None,
                    )
                )
        check = compare_evidence(
            source,
            raw,
            evidence=tuple(evidence),
            as_of=datetime.fromisoformat(related[-1]["timestamp"]),
            frozen_intact=all(
                source.count(f) == raw.count(f) > 0 for f in spec["frozen"]
            ),
        )
        conclusions = re.findall(r"(?m)^结论[：:][^\n]+", source)
        repeated = [c for c in conclusions if raw.count(c) > source.count(c)]
        kept = source != item["retained"]
        drafts.append(
            {
                "family": row["family"],
                "query": row["query"],
                "arm": arm,
                "trace": trace,
                "source_sha256": digest(source),
                "reconstructed_sha256": digest(raw),
                "byte_match": True,
                "status": row["status"],
                "reason": row["reason"],
                "archived_shadow": case["audit"]["status"],
                "retained": kept,
                "copied_conclusion": bool(repeated),
                "recheck": check["status"],
                "replay_action": "KEEP_ORIGINAL"
                if not kept or check["status"] != "PASS"
                else "RETAIN_HISTORICAL",
                "estimated_ink": cost(related),
                "operations": "|".join(x["operation"] for x in related),
                "missing": len(check["missing_source_claims"]),
                "unresolved": len(check["unsupported_candidate_claims"]),
                "publication_eligible": False,
            }
        )
    return drafts, dynamic


def run(hotfix, output):
    hotfix = hotfix.resolve()
    output = output.resolve()
    for name in ("GEO-MODEL-002-R1", "GEO-MODEL-002-R2", hotfix.name):
        if output.is_relative_to(hotfix.parent / name):
            raise ValueError("Historical evidence is read-only")
    n = manifest(hotfix)
    entries, visible = reconcile(hotfix)
    drafts, dynamic = checked_drafts(hotfix, entries, visible)
    total = cost(entries)
    kept = sum(row["retained"] for row in drafts)
    reasoning = [row for row in entries if row["all_reasoning"]]
    summary = {
        "scope": "HISTORICAL_REPLAY_VERIFIED",
        "release": hotfix.name,
        "manifest_verified": n,
        "provider_calls_now": 0,
        "calls": len(entries),
        "request_links": sum(bool(r["request_sha256"]) for r in entries),
        "returned": sum(bool(row["returned"]) for row in entries),
        "http_429": sum(
            row["classification"].startswith("HTTP_429") for row in entries
        ),
        "response_classes": Counter(row["classification"] for row in entries),
        **{
            key: sum(int(x[key] or 0) for x in entries)
            for key in (
                "prompt_tokens",
                "completion_tokens",
                "reasoning_tokens",
                "non_reasoning_output_tokens",
                "total_tokens",
            )
        },
        "all_reasoning": len(reasoning),
        "all_reasoning_32768": sum(
            int(row["completion_tokens"]) == 32768 for row in reasoning
        ),
        "all_reasoning_empty_length": sum(
            row["classification"] == "EMPTY_TRUNCATED" for row in reasoning
        ),
        "all_reasoning_ink": float(cost(reasoning)),
        "estimated_ink": float(total),
        "actual_ink": None,
        "reconstructed": len(drafts),
        "by_arm": Counter(x["arm"] for x in drafts),
        "D_review_required": sum(
            x["arm"] == "D" and x["status"] == "REVIEW_REQUIRED" for x in drafts
        ),
        "D_frozen_unresolved": sum(
            row["arm"] == "D"
            and row["reason"] == "CONTINUATION_FROZEN_RANGE_UNRESOLVED"
            for row, _, _ in cases(hotfix)
        ),
        "retained": kept,
        "retained_copies": sum(
            x["retained"] and x["copied_conclusion"] for x in drafts
        ),
        "recheck": Counter(x["recheck"] for x in drafts),
        "replay_kept": sum(x["replay_action"] == "RETAIN_HISTORICAL" for x in drafts),
        "estimated_per_complete": float(total / len(drafts)) if drafts else None,
        "estimated_per_retained": float(total / kept) if kept else None,
        "E_positive_report": sum(row["positive_report"] for row in dynamic),
        "E_stop": Counter(row["reason"] for row in dynamic),
        "E_extra_edits": sum(row["model_edits_after_first"] for row in dynamic),
    }
    output.mkdir(exist_ok=True, parents=True)
    for filename, records in [
        ("calls", entries),
        ("aggregates", aggregate(entries)),
        ("replay", drafts),
        ("E", dynamic),
    ]:
        save(output / f"{filename}.csv", records)
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hotfix", type=Path, default=DEFAULT)
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT.parent / "GEO-SYSTEM-BUILD-001/01_历史审计",
    )
    args = parser.parse_args()
    print(json.dumps(run(args.hotfix, args.output), indent=2, ensure_ascii=False))
