"""Read frozen local generation and provider receipts without remote calls."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from scripts.run_pipeline099 import model_prompt, write

MODEL_ARMS = ("G05", "G06", "G07")


def audit(qwen, provider):
    with provider.open(encoding="utf-8-sig", newline="") as handle:
        old = list(csv.DictReader(handle))
    families = json.loads(qwen.read_text(encoding="utf8"))
    rows = []
    for family in families:
        base = family["original"]
        for arm in MODEL_ARMS:
            r = family["arms"][arm]
            source = base if arm != "G07" else family["arms"]["G04"]["retained"]
            candidate = r.get("candidate")
            if r.get("prompt_sha256") and (
                fingerprint(model_prompt(arm, source, family["article_id"]))
                != r["prompt_sha256"]
                or fingerprint(source) != r["input_sha256"]
            ):
                raise ValueError("frozen model input changed")
            findings = r.get("findings", [])
            observations = {}
            for label, codes in {
                "SCOPED_CLAIM_CHANGE": {"SCOPED_FACT_LOST", "ORIGINAL_CLAIM_OMITTED"},
                "UNALIGNED_CLAIM": {"UNSUPPORTED_CLAIM", "CITATION_UNVERIFIED"},
                "OWNER_OR_RELATION_RULE": {"OWNER_OR_RELATION_CHANGED"},
                "NUMERIC_OR_UNIT_RULE": {"NUMERIC_OR_UNIT_CONFLICT"},
                "PROTECTED_MARKUP_RULE": {"TABLE_OR_CITATION_CHANGED"},
            }.items():
                if hits := sorted(set(findings) & codes):
                    observations[label] = hits
            state = r["status"]
            if state == "GENERATED" and not candidate:
                state = "EMPTY_CONTENT"
            elif candidate == source:
                state = "COPIED_INPUT"
            elif r.get("independent") == "PASS":
                state = (
                    "VERIFIED_RETAINED"
                    if r.get("accepted_research")
                    else "VERIFIED_NO_SELECTION_GAIN"
                )
            rows.append(
                {
                    "family": family["article_id"],
                    "group": arm,
                    "status": state,
                    "protocol_status": r.get("protocol_status"),
                    "finish": r.get("finish_reason"),
                    "verdict": r.get("independent"),
                    "findings": findings,
                    "rule_observations": observations,
                    "usage": r.get("usage"),
                    "latency_ms": r.get("latency_ms"),
                    "edited_chars": r.get("candidate_edit_characters"),
                    "input_sha256": r.get("input_sha256"),
                    "candidate_sha256": fingerprint(candidate) if candidate else None,
                    "selected": r.get("accepted_research", False),
                    "independent_human_error_label": None,
                }
            )
    provider_groups = Counter(
        (r["status"], r["outcome"], r["verification"]) for r in old
    )
    return rows, {
        "historical_qwen": {
            arm: {
                "states": dict(Counter(r["status"] for r in rows if r["group"] == arm)),
                "verdicts": dict(
                    Counter(r["verdict"] for r in rows if r["group"] == arm)
                ),
            }
            for arm in MODEL_ARMS
        },
        "qwen_context_tokens_configured": 1024,
        "qwen_generation_token_cap_requested": 896,
        "model_rule_categories": dict(
            Counter(k for row in rows for k in row["rule_observations"])
        ),
        "deepseek_historical_attempt_rows": len(old),
        "deepseek_row_status": [
            {"status": s, "outcome": o, "verification": v, "n": n}
            for (s, o, v), n in sorted(provider_groups.items())
        ],
        "deepseek_attempts_with_explicit_actual_ink": sum(
            bool(r.get("actual_ink")) for r in old
        ),
        "verified_human_false_blocks": None,
        "actual_fit_and_selection": "Historical responses only. No provider call.",
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("qwen", type=Path)
    cli.add_argument("provider", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    rows, summary = audit(args.qwen, args.provider)
    args.output.mkdir(parents=True, exist_ok=True)
    write(args.output / "逐响应诊断-仅本机.json", rows)
    write(args.output / "historical-model-build118.json", summary)


if __name__ == "__main__":
    main()
