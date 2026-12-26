"""Explain uncovered questions in the exact BUILD-105 candidate retrieval view."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.experiments.context_packing import Packing, Passage, pack
from geo.experiments.local_pilot_retrieval import rank
from scripts.retrieval_compare099 import dense_index, pool, selected_article
from scripts.run_pipeline099 import ARMS, offline_database, write

BUDGET = 256


def trace(family, query, arm, index):
    body, provenance = selected_article(family, arm, True)
    documents = pool(family, body, "paragraph")
    ranking = rank(query["question"], documents, index)["rrf"]
    if any(
        documents[key] != expected
        for key, expected in pool(family, family["original"], "paragraph").items()
        if not key.startswith("target/")
    ):
        raise ValueError("competitor pool changed")
    top = [
        Passage(
            row["key"],
            documents[row["key"]],
            role="target" if row["key"].startswith("target/") else "other",
        )
        for row in ranking[:5]
    ]
    packed = pack(top, BUDGET, Packing.TOKEN_TRUNCATION)
    visible = {
        row["passage_id"]: documents[row["passage_id"]]
        .encode()[: row["passage_byte_span"][1]]
        .decode()
        for row in packed["trace"]
        if row["passage_byte_span"]
    }
    placements = []
    for fact in query["required_evidence"]:
        quote = fact["quote"]
        matching = [
            row
            for row in ranking
            if row["key"].startswith("target/") and quote in documents[row["key"]]
        ]
        covered = any(quote in visible.get(row["key"], "") for row in matching)
        cause = (
            "VISIBLE"
            if covered
            else "QUOTE_ABSENT_FROM_SELECTED_TEXT"
            if quote not in body
            else "QUOTE_SPLIT_OR_UNRANKED"
            if not matching
            else "OUTSIDE_TOP_FIVE"
            if matching[0]["rank"] > 5
            else "CONTEXT_BUDGET"
        )
        placements.append(
            {
                "field": fact["field"],
                "covered": covered,
                "cause": cause,
                "chunks": matching,
            }
        )
    baseline = family["original"]
    replacements = [
        {"kind": tag, "before": [a, b], "after": [c, d]}
        for tag, a, b, c, d in SequenceMatcher(
            None, baseline, body, autojunk=False
        ).get_opcodes()
        if tag != "equal"
    ]
    receipt = family["arms"][arm]
    return {
        "arm": arm,
        "article": body,
        "input_sha256": fingerprint(body),
        "selection": provenance,
        "actual_operations": [
            {"operation": step["operation"], "verdict": step["verdict"]}
            for step in receipt.get("rounds", [])
        ],
        "retained_changed": receipt["retained"] != baseline,
        "candidate_status": receipt["status"],
        "candidate_verdict": receipt.get("independent") or receipt.get("verdict"),
        "actual_changes": replacements,
        "paragraphs": documents,
        "ranks": ranking,
        "packing": packed["trace"],
        "used_tokens": packed["used"],
        "facts": placements,
        "coverage": sum(row["covered"] for row in placements) / len(placements)
        if placements
        else None,
    }


def frozen_primary(path):
    grouped = defaultdict(dict)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if (row["method"], row["split"], row["budget"]) != (
                "rrf",
                "paragraph",
                "256",
            ):
                continue
            key = row["family"], row["query_id"]
            if row["arm"] in grouped[key]:
                raise ValueError("duplicate frozen primary observation")
            grouped[key][row["arm"]] = row
    if any(set(arms) != set(ARMS) for arms in grouped.values()):
        raise ValueError("incomplete frozen primary")
    return grouped


def pins(family, query):
    document = family["original"]
    result = []
    for evidence in query["required_evidence"]:
        quote = evidence["quote"]
        a = document.find(quote)
        if a < 0 or document.find(quote, a + 1) >= 0:
            raise ValueError("ambiguous required source evidence")
        result.append(
            {
                "field": evidence["field"],
                "quote": quote,
                "span": [a, a + len(quote)],
                "original_label_span": [evidence.get("start"), evidence.get("end")],
            }
        )
    return result


def audit(families, frozen, index):
    cases = []
    reasons = Counter()
    observed_operations = defaultdict(Counter)
    for family in families:
        for question in family["queries"]:
            identity = family["article_id"], question["intent"]
            observed = frozen[identity]
            value = observed["G00"]["unique_evidence_coverage"]
            if not value or float(value) == 1:
                continue
            arms = [trace(family, question, arm, index) for arm in ARMS]
            root = arms[0]
            missing = [row for row in root["facts"] if not row["covered"]]
            reasons.update(row["cause"] for row in missing)
            baseline_placements = {
                row["field"]: row for row in root["facts"] if not row["covered"]
            }
            edited = [row for row in arms if row["actual_changes"]]
            for run in arms:
                observed_operations[run["arm"]].update(
                    step["operation"] for step in run["actual_operations"]
                )
                record = observed[run["arm"]]
                if run["coverage"] != float(record["unique_evidence_coverage"]) or (
                    run["used_tokens"] != int(record["observed_context_tokens"])
                ):
                    raise ValueError("historical coverage/token replay diverged")
                improved = [
                    fact["field"]
                    for fact in run["facts"]
                    if fact["covered"] and fact["field"] in baseline_placements
                ]
                run["uncovered_facts_recovered"] = improved
                run["evidence_placement_changes"] = [
                    fact["field"]
                    for fact in run["facts"]
                    if fact["field"] in baseline_placements
                    and fact["chunks"] != baseline_placements[fact["field"]]["chunks"]
                ]
                run["why_no_improvement"] = (
                    "BASELINE"
                    if run["arm"] == "G00"
                    else "ORIGINAL_SELECTED"
                    if not run["actual_changes"]
                    else "COVERAGE_NOT_IMPROVED"
                    if run["coverage"] <= root["coverage"]
                    else "COVERAGE_IMPROVED"
                )
            cases.append(
                {
                    "family": identity[0],
                    "intent": identity[1],
                    "industry": family["industry"],
                    "query": question["question"],
                    "answerability": question["answerability"],
                    "necessary": pins(family, question),
                    "available_strategies_historical_logged": None,
                    "configured_strategy_scope": {
                        "G01": ["STR_CORE_0001"],
                        "G02": ["STR_CORE_0001"],
                        "G03": ["STR_CORE_0001", "STR_CORE_0011"],
                        "G04": ["STR_CORE_0001", "STR_CORE_0011"],
                    },
                    "diagnosis": {
                        "uncovered": missing,
                        "verified_edited_arms": len(edited),
                        "improved_arms": [
                            r["arm"] for r in arms if r["coverage"] > root["coverage"]
                        ],
                    },
                    "runs": arms,
                }
            )
    return cases, reasons, observed_operations


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("evidence", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    original = json.loads(
        (args.evidence / "article-runs-private-local.json").read_text(encoding="utf8")
    )
    primary = frozen_primary(args.evidence / "verified-candidate-retrieval-pairs.csv")
    snapshot = json.loads(
        (args.evidence / "candidate-comparison-summary.json").read_text(encoding="utf8")
    )["dense"]["snapshot_sha256"]
    with offline_database() as db:
        for index, receipt in dense_index(db, original, verified_candidate=True):
            if receipt["snapshot_sha256"] != snapshot:
                raise ValueError("frozen dense index hash changed")
            cases, reasons, operations = audit(original, primary, index)
    if len(cases) != 43:
        raise ValueError("unexpected frozen headroom cohort")
    args.output.mkdir(parents=True, exist_ok=True)
    write(args.output / "逐题审计-仅本机.json", cases)
    usage = Counter((run["arm"], run["selection"]) for c in cases for run in c["runs"])
    outputs = Counter(
        (r["arm"], r["why_no_improvement"]) for c in cases for r in c["runs"]
    )
    summary = {
        "work_package": "BUILD-116",
        "scope": "FROZEN_BUILD105_SYNTHETIC_PRIMARY_AUDIT",
        "query_count": len(cases),
        "family_count": len({c["family"] for c in cases}),
        "validated_arm_queries": sum(len(c["runs"]) for c in cases),
        "dense_snapshot_matches": True,
        "old_coverage_and_cost_match": True,
        "baseline_missing_evidence_by_cause": dict(reasons),
        "actual_operation_query_counts": {
            arm: dict(counts) for arm, counts in operations.items() if counts
        },
        "edited_query_arms_with_no_coverage_gain": sum(
            bool(run["actual_changes"])
            and run["why_no_improvement"] == "COVERAGE_NOT_IMPROVED"
            for case in cases
            for run in case["runs"]
        ),
        "selection_counts": [
            {"arm": a, "selection": s, "count": n}
            for (a, s), n in sorted(usage.items())
        ],
        "outcomes": [
            {"arm": a, "result": s, "count": n} for (a, s), n in sorted(outputs.items())
        ],
        "g01_g02_selected_text_identical": sum(
            case["runs"][1]["input_sha256"] == case["runs"][2]["input_sha256"]
            for case in cases
        ),
        "available_actions_logged": False,
        "equivalent_phrasing_gold": None,
    }
    write(args.output / "zero-gain-build116.json", summary)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
