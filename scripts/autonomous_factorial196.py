"""Four-arm local study of independently verified heading repair and exact paragraph split."""

import argparse
import json
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.build_strategy.engine import execute
from geo.build_verify import verify
from geo.generation.local_layout_candidates import evaluate_candidate, variants
from geo.studio.article import parse_snapshot
from scripts.autonomous_cross_corpus190 import ranked
from scripts.geo_research_runner import store


def heading_candidate(original, query):
    version = fingerprint(original)
    previous = 0
    for block in parse_snapshot(original, "markdown").blocks:
        level = block.heading_level
        if not level or block.source_start is None:
            continue
        required_level = min(6, previous + 1)
        previous = level
        if level <= required_level:
            continue
        a, b = block.source_start, block.source_end
        actual = execute(
            "OP_11A",
            {
                "tenant": "isolated-natural-factorial",
                "version": version,
                "text": original,
                "frozen": [],
                "target": original[a:b],
                "start": a,
                "query": query,
            },
        )
        if not actual["changed"]:
            continue
        patches = [
            {"start": l, "end": r, "before": original[l:r], "after": after}
            for l, r, after in actual["details"]["edits"]
        ]
        if len(patches) != 1:
            raise ValueError("heading action did not return exactly one source patch")
        audit = verify(
            original,
            actual["text"],
            patches=patches,
            source_sha256=version,
            queries=[query],
        )
        if audit["status"] == "PASS":
            return actual["text"], patches[0]


def merge(original, query, one, two):
    edits = sorted((one, two), key=lambda patch: patch["start"])
    left, right = edits
    if left["start"] == right["start"] or left["end"] > right["start"]:
        return None
    text = original
    for edit in reversed(edits):
        a, b = edit["start"], edit["end"]
        text = text[:a] + edit["after"] + text[b:]
    audit = verify(
        original,
        text,
        patches=edits,
        source_sha256=fingerprint(original),
        queries=[query],
    )
    return text if audit["status"] == "PASS" else None


def experiment(docs, assignments, rival_by_sector):
    queries = {}
    for row in sorted(
        assignments, key=lambda r: fingerprint(r["family"] + "/" + r["text"])
    ):
        if row["split"] == "held_out":
            queries.setdefault(row["family"], row)
    trials = []
    selection = Counter()
    for doc in docs:
        source = doc["research_text"]
        q = queries.get(doc["family"])
        if not q:
            continue
        a, b = q["answer_scope"]
        anchor = source[a:b].split("。", 1)[0].strip()
        if not 16 <= len(anchor) <= 120:
            selection["UNSUITABLE_EXACT_ANSWER_ANCHOR"] += 1
            continue
        query = q["text"]
        heading = heading_candidate(source, query)
        if not heading:
            selection["NO_VERIFIED_HEADING_PATCH"] += 1
            continue
        for variant in variants(source, fmt="markdown"):
            result = evaluate_candidate(source, variant, queries=[query])
            if result["verdict"] != "PASS":
                continue
            both = merge(source, query, heading[1], result["patch"])
            if both is not None:
                break
        else:
            selection["NO_COMPATIBLE_VERIFIED_SPLIT"] += 1
            continue
        selection["COMPLETE_FOUR_ARMS"] += 1
        scores = {}
        for label, prose in (
            ("NONE", source),
            ("HEADING_ONLY", heading[0]),
            ("SPLIT_ONLY", result["candidate"]),
            ("BOTH", both),
        ):
            ctx, cost = ranked(prose, rival_by_sector[doc["sector"]], query, 512)
            scores[label] = {
                "evidence_visible": any(
                    item["role"] == "target" and anchor in item["text"] for item in ctx
                ),
                "packed_tokens": cost,
                "draft_sha256": fingerprint(prose),
            }
        trials.append(
            {
                "family": doc["family"],
                "sector": doc["sector"],
                "measured": scores,
                "heading_patch": heading[1],
                "split_patch": result["patch"],
            }
        )
    directions = Counter()
    paired = {arm: Counter() for arm in ("HEADING_ONLY", "SPLIT_ONLY", "BOTH")}
    for row in trials:
        values = {k: int(v["evidence_visible"]) for k, v in row["measured"].items()}
        for arm, counts in paired.items():
            counts[str(values[arm] - values["NONE"])] += 1
        interaction = (
            values["BOTH"]
            - values["HEADING_ONLY"]
            - values["SPLIT_ONLY"]
            + values["NONE"]
        )
        directions[str(interaction)] += 1
    return trials, {
        "reused_original_only_frozen_families": len(queries),
        "selection": dict(selection),
        "compatible_independent_families": len(trials),
        "action_a": "OP_11A",
        "action_b": "RESEARCH_LAYOUT_SPLIT",
        "arms": ["NONE", "HEADING_ONLY", "SPLIT_ONLY", "BOTH"],
        "literal_evidence_visible": {
            arm: sum(r["measured"][arm]["evidence_visible"] for r in trials)
            for arm in ("NONE", "HEADING_ONLY", "SPLIT_ONLY", "BOTH")
        },
        "paired_direction_relative_to_original": {
            arm: dict(counts) for arm, counts in paired.items()
        },
        "observed_lexical_interaction_counts": dict(directions),
        "budget": 512,
        "human_quality_effect": None,
        "platform_causal_effect": None,
        "formal_writes": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("assignments", type=Path)
    parser.add_argument("rivals", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--aggregate", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    docs, qs, rivals = (
        json.loads(path.read_text(encoding="utf8"))
        for path in (args.corpus, args.assignments, args.rivals)
    )
    trials, result = experiment(docs, qs, {r["sector"]: r["peers"][:5] for r in rivals})
    store(args.out / "factorial-private-local.json", trials)
    store(args.out / "aggregate.json", result)
    if args.aggregate:
        store(args.aggregate, result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
