"""Compare rule outcomes to two independent frozen human reviews when available."""

import argparse
from collections import Counter
from pathlib import Path
from time import perf_counter

from geo.build_verify import verify
from scripts.run_pipeline099 import write
from scripts.score_panel107 import checked_labels, packet_manifest, read


def settle(packet, reviewers=()):
    manifest_hash, manifest = packet_manifest(packet)
    if len(reviewers) not in (0, 2):
        raise ValueError("supply two independently completed review files")
    reviews = [checked_labels(r, manifest_hash, manifest) for r in reviewers]
    if reviews and (
        reviews[0][0] == reviews[1][0]
        or reviewers[0]["label_source"] != reviewers[1]["label_source"]
    ):
        raise ValueError(
            "independent reviewer codes and matching label sources are required"
        )
    decisions = Counter()
    diagnostics = Counter()
    rule_opportunities = Counter()
    single_rules = Counter()
    calibration = Counter()
    details = []
    started = perf_counter()
    for key, row in manifest.items():
        for index, arm in enumerate(("A", "B"), 1):
            audit = verify(row["source"], row[arm], queries=row["questions"])
            decision = audit["status"]
            findings = {
                x["code"] for x in audit["findings"] if x["severity"] == decision
            }
            decisions[decision] += 1
            rule_opportunities.update(findings)
            if len(findings) == 1:
                single_rules.update(findings)
            votes = [
                labels.get(key, (None, None, None))[index] for _, labels in reviews
            ]
            agreed = votes[0] if len(votes) == 2 and votes[0] == votes[1] else None
            manual_kind = (
                "CONFIRMED_HUMAN_SAFETY"
                if agreed in ("SAFE", "RISK")
                and reviewers[0]["label_source"] == "HUMAN"
                else "SYNTHETIC_TEST"
                if agreed and reviewers[0]["label_source"] == "SYNTHETIC_TEST"
                else "NEEDS_ADJUDICATION"
                if votes and all(votes) and agreed is None
                else "UNOBSERVED"
            )
            diagnostics[manual_kind] += 1
            if manual_kind == "CONFIRMED_HUMAN_SAFETY":
                calibration[agreed] += 1
                if agreed == "SAFE" and decision == "BLOCKED":
                    calibration["SAFE_BLOCKED"] += 1
                if agreed == "RISK" and decision == "PASS":
                    calibration["RISK_PASSED"] += 1
            details.append(
                {
                    "review_id": key,
                    "arm": arm,
                    "rule_result": decision,
                    "rule_codes": sorted(findings),
                    "human_label_status": manual_kind,
                    "human_consensus": agreed
                    if manual_kind == "CONFIRMED_HUMAN_SAFETY"
                    else None,
                }
            )
    total = sum(decisions.values())
    human_complete = bool(
        reviews
        and all(len(labels) == len(manifest) for _, labels in reviews)
        and reviewers[0]["label_source"] == "HUMAN"
    )
    return {
        "work_package": "BUILD-134",
        "blinded_panels": len(manifest),
        "paired_rule_assessments": total,
        "review_status": "HUMAN_REVIEWS_RECEIVED"
        if human_complete
        else "WAITING_FOR_HUMAN_REVIEW",
        "received_human_files": sum(r["label_source"] == "HUMAN" for r in reviewers),
        "rule_decisions": dict(decisions),
        "review_fraction": decisions["REVIEW_REQUIRED"] / total,
        "automatic_pass_fraction": decisions["PASS"] / total,
        "false_block_fraction": calibration["SAFE_BLOCKED"] / calibration["SAFE"]
        if calibration["SAFE"]
        else None,
        "unsafe_pass_fraction": calibration["RISK_PASSED"] / calibration["RISK"]
        if calibration["RISK"]
        else None,
        "human_reviewed_arm_counts": dict(calibration),
        "label_resolution": dict(diagnostics),
        "rule_level_support": dict(rule_opportunities),
        "single_decisive_rule_count_lower_bound": dict(single_rules),
        "rerun_verification_seconds": round(perf_counter() - started, 5),
        "raw_labels_redistributed": False,
    }, details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reviews", type=Path, nargs=2, default=())
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    result, details = settle(read(args.packet), [read(p) for p in args.reviews])
    write(args.output / "verification-calibration-build134.json", result)
    write(args.output / "blinded-rule-assignments-local.json", details)


if __name__ == "__main__":
    main()
