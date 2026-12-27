"""Evaluate multiple legal structural candidates on unseen Chinese source families."""

import argparse
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from geo.application.hybrid_retrieval import tokenize
from geo.build_strategy import fingerprint
from geo.experiments.local_pilot_retrieval import rank
from geo.generation.local_layout_candidates import evaluate_candidate, variants
from scripts.evaluate_real119 import indexed_passages, shown
from scripts.run_competition139 import terms
from scripts.run_local_patch118 import read_jsonl
from scripts.run_pipeline099 import write


def freeze(dataset, competitors, excluded):
    banned = {
        row["family"] for row in read_jsonl(competitors / "excerpt-targets.jsonl")
    }
    rivals = read_jsonl(competitors / "excerpt-competitors.jsonl")
    banned.update(row["family"] for row in rivals)
    for path in excluded:
        panel = json.loads(path.read_text(encoding="utf8"))
        if isinstance(panel, dict):
            panel = next(
                v
                for v in panel.values()
                if isinstance(v, list) and v and "family" in v[0]
            )
        banned.update(c["family"] for c in panel)
    d = {
        row["id"]: row
        for row in read_jsonl(dataset / "documents.jsonl")
        if row["dataset"] == "cmrc"
        and row["family"] not in banned
        and 235 <= len(row["text"]) <= 1100
    }
    q = {
        row["id"]: row["query"]
        for row in read_jsonl(dataset / "queries.jsonl")
        if row["dataset"] == "cmrc"
    }
    relevant = {}
    for row in read_jsonl(dataset / "qrels.jsonl"):
        if (
            row["document_id"] in d
            and row["source_answer_spans"]
            and row["query_id"] in q
        ):
            relevant.setdefault(row["document_id"], row)
    rivals = [
        (row, terms(row["text"]))
        for row in rivals
        if row["evaluation_split"] == "held_out"
    ]
    examples = []
    seen = set()
    for doc in sorted(d.values(), key=lambda item: fingerprint(item["id"])):
        if doc["family"] in seen or doc["id"] not in relevant:
            continue
        gold = relevant[doc["id"]]
        query = q[gold["query_id"]]
        focus = terms(query)
        ordered = sorted(
            rivals, key=lambda pair: (-len(focus & pair[1]), fingerprint(pair[0]["id"]))
        )
        examples.append(
            {
                "family": doc["family"],
                "body": doc["text"],
                "query": query,
                "answer_spans": gold["source_answer_spans"],
                "sha256": doc["sha256"],
                "opponents": {
                    f"C{i}": item["text"] for i, (item, _) in enumerate(ordered[:5])
                },
            }
        )
        seen.add(doc["family"])
        if len(examples) == 24:
            return examples
    raise ValueError("insufficient untouched natural families")


def measurements(body, query, opponents):
    passages = indexed_passages(body, opponents)
    rows = rank(query, passages, None)["bm25"]
    packed, _ = shown(passages, [r["key"] for r in rows[:5]], 256)
    target = "\n".join(value for key, value in packed if key.startswith("T/"))
    return {
        "proxy": len(set(tokenize(query)) & set(tokenize(target))),
        "actual_exposed_text": target,
    }


def probe(case):
    baseline = measurements(case["body"], case["query"], case["opponents"])
    legal = []
    for candidate in variants(case["body"], fmt="text"):
        outcome = evaluate_candidate(case["body"], candidate, queries=[case["query"]])
        if outcome["verdict"] != "PASS":
            continue
        visibility = measurements(
            outcome["candidate"], case["query"], case["opponents"]
        )
        legal.append(
            {
                "proposal": asdict(candidate),
                "outcome": outcome,
                "visibility": visibility,
            }
        )
    winner = max(
        legal,
        key=lambda row: (row["visibility"]["proxy"], -row["proposal"]["start"]),
        default=None,
    )
    selected = (
        winner if winner and winner["visibility"]["proxy"] > baseline["proxy"] else None
    )
    # Only after choosing by proxy do we access adjudicated original spans.
    anchors = {case["body"][a:b] for a, b in case["answer_spans"]}
    original = int(any(value in baseline["actual_exposed_text"] for value in anchors))
    for row in legal:
        row["gold_coverage"] = int(
            any(value in row["visibility"]["actual_exposed_text"] for value in anchors)
        )
    return {
        "case": case,
        "original_observation": original,
        "legal": legal,
        "selected": selected,
        "selected_observation": selected["gold_coverage"] if selected else original,
    }


def report(rows):
    deltas = Counter(
        r["selected_observation"] - r["original_observation"] for r in rows
    )
    return {
        "independent_families": len(rows),
        "research_only": True,
        "candidate_styles": ["EXACT_LAYOUT_SPLIT"],
        "paired_safe_candidates": sum(len(r["legal"]) for r in rows),
        "no_safe_candidate": sum(not r["legal"] for r in rows),
        "one_safe_candidate": sum(len(r["legal"]) == 1 for r in rows),
        "multiple_safe_candidates": sum(len(r["legal"]) > 1 for r in rows),
        "multiple_distinct_observed_coverage": sum(
            len({c["gold_coverage"] for c in r["legal"]}) > 1 for r in rows
        ),
        "no_op": sum(r["selected"] is None for r in rows),
        "selected_modified": sum(r["selected"] is not None for r in rows),
        "selected_quote_coverage": {
            "improved": deltas[1],
            "unchanged": deltas[0],
            "regressed": deltas[-1],
        },
        "approved_live_versions": 0,
        "actual_platform_effect": None,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, required=True)
    p.add_argument("--competitors", type=Path, required=True)
    p.add_argument("--exclude", type=Path, action="append", default=[])
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cases = freeze(args.dataset, args.competitors, args.exclude)
    write(args.out / "freeze-private-local.json", cases)
    records = [probe(case) for case in cases]
    write(args.out / "choices-private-local.json", records)
    summary = report(records)
    write(args.out / "aggregate.json", summary)
    if args.aggregate:
        write(args.aggregate, summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
