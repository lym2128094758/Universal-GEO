"""Replay every blind output under the current lexical and adjudication contract."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from geo.experiments.competition_metrics import FROZEN_REFERENCE, VERSION, measure
from geo.experiments.paired_research import Pair, report
from scripts.run_competition139 import grade
from scripts.run_pipeline099 import write

METRICS = (
    "target_in_context",
    "target_anchor_coverage",
    "local_target_citation",
    "effective_target_literal",
    "effective_target_only_literal",
    "answer_anchor_fraction",
    "target_only_answer_anchor_fraction",
    "literal_quote_integrity",
    "mrr",
    "ndcg@5",
)


def replay(raw):
    cases = {r["family"]: r for r in raw["cases"]}
    rows = []
    for item in raw["rows"]:
        case = cases[item["family"]]
        source = case["target"]["text"]
        body = case["target"]["revision"]["text"] if item["arm"] == "edited" else source
        row = item | {
            "grade": grade(
                item.get("response", {"text": ""}), item["context"], item["spans"]
            )
        }
        rows.append(
            row | {"metrics": measure(row, body_original=source, body_effective=body)}
        )
    return rows


def contrasts(rows):
    pairs = defaultdict(dict)
    for row in rows:
        scenario = (row["experiment"], row["size"], row.get("opponent_policy", "none"))
        pairs[scenario].setdefault(row["family"], {})[row["arm"]] = row
    result = {}
    gain_cost = {}
    for scenario, families in sorted(pairs.items()):
        key = "/".join(map(str, scenario))
        if scenario[0] == "D":
            continue
        result[key] = {}
        for name in METRICS:
            observations = []
            for family, arms in families.items():
                control = arms["original"]["metrics"].get(name)
                edited = arms["edited"]["metrics"].get(name)
                observations.append(
                    Pair(
                        family,
                        "frozen",
                        control,
                        edited,
                        edited,
                        "VERIFIED_EDIT" if edited is not None else "MISSING",
                        candidate_control=control,
                    )
                )
            result[key][name] = report(observations, seed=9142, strata=False)[
                "assigned"
            ]
        observed = result[key]["effective_target_literal"]
        total_cost = sum(
            arms["edited"]["metrics"]["edit_characters"] for arms in families.values()
        )
        gain_cost[key] = (
            observed["mean"] * observed["families"] / total_cost
            if observed["mean"] is not None
            and total_cost
            and not observed["missing_comparisons"]
            else None
        )
    return result, gain_cost


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    raw = json.loads(args.input.read_text(encoding="utf8"))
    rows = replay(raw)
    values, cost = contrasts(rows)
    ablation = []
    baseline = {
        r["family"]: r
        for r in rows
        if r["experiment"] == "A" and r["arm"] == "original" and r["size"] == 5
    }
    for row in rows:
        if row["experiment"] == "D":
            base = baseline[row["family"]]
            a = [
                (r["alias"], r["text"]) for r in base["context"] if r["role"] == "peer"
            ]
            b = [(r["alias"], r["text"]) for r in row["context"]]
            ablation.append(
                {
                    "family": row["family"],
                    "same_peers_and_aliases": a == b,
                    "same_peer_text_in_order": [x[1] for x in a] == [x[1] for x in b],
                    "full_answer_anchor": base["grade"].get("answer_anchor"),
                    "removed_answer_anchor": row["grade"].get("answer_anchor"),
                }
            )
    failed = []
    for row in rows:
        observed = row["grade"]
        review = (
            "NONPARSE"
            if not observed["parse_ok"]
            else "TARGET_CITATION_WITHOUT_LITERAL_ANSWER_SUPPORT"
            if observed["target_cited"] and not observed["effective_target_literal"]
            else None
        )
        if review:
            failed.append(row | {"diagnostic": review})
    args.out.mkdir(parents=True, exist_ok=True)
    write(args.out / "replayed-metrics-private-local.json", rows)
    write(args.out / "failures-private-local.json", failed)
    write(args.out / "ablation-private-local.json", ablation)
    summary = {
        "metrics_version": VERSION,
        "frozen_reference_only": FROZEN_REFERENCE,
        "retrieval_gold_scope": "one adjudicated CMRC target; competing sources unjudged",
        "quote_scope": "literal quote and one annotated answer alternative, not semantic review",
        "reviewed_semantic_endpoints": 0,
        "paired_by_family": values,
        "effective_literal_gain_per_edit_character": cost,
        "failure_classes": dict(Counter(r["diagnostic"] for r in failed)),
        "ablation": {
            "families": len(ablation),
            "peer_text_matched": sum(r["same_peer_text_in_order"] for r in ablation),
            "peer_alias_matched": sum(r["same_peers_and_aliases"] for r in ablation),
            "answer_anchor_switches": sum(
                r["full_answer_anchor"] != r["removed_answer_anchor"]
                for r in ablation
                if r["full_answer_anchor"] is not None
                and r["removed_answer_anchor"] is not None
            ),
        },
    }
    if args.aggregate:
        write(args.aggregate, summary)
    write(args.out / "aggregate.json", summary)


if __name__ == "__main__":
    main()
