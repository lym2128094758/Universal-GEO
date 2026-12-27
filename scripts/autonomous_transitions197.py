"""Reparse and verify at each accepted 1, 3, and 5 step natural-document checkpoint."""

import argparse
import json
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.build_strategy.engine import execute
from geo.build_verify import verify
from geo.generation.local_layout_candidates import evaluate_candidate, variants
from scripts.autonomous_cross_corpus190 import ranked
from scripts.geo_research_runner import run_items, store

CHECKPOINTS = (0, 1, 3, 5)


def shift(point, applied):
    return point + sum(
        len(p["after"]) - len(p["before"]) for p in applied if p["end"] <= point
    )


def apply_step(original, current, query, patch, applied):
    a, b = patch["start"], patch["end"]
    left, right = shift(a, applied), shift(b, applied)
    if current[left:right] != patch["before"]:
        return None, "MOVED_ORIGINAL_SLOT_MISMATCH"
    if a == b:
        candidate = next(
            (
                r
                for r in variants(current, fmt="markdown", maximum=30)
                if r.start == left
            ),
            None,
        )
        if candidate is None:
            return None, "SPLIT_INELIGIBLE_AFTER_REPARSE"
        trial = evaluate_candidate(current, candidate, queries=[query])
        if trial["verdict"] != "PASS":
            return None, trial["verdict"]
        draft = trial["candidate"]
    else:
        version = fingerprint(current)
        trial = execute(
            "OP_11A",
            {
                "tenant": "isolated-natural-temporal",
                "text": current,
                "version": version,
                "target": patch["before"],
                "start": left,
                "query": query,
                "frozen": [],
            },
        )
        if not trial["changed"]:
            return None, trial["reason"]
        edits = trial["details"]["edits"]
        if edits != [[left, right, patch["after"]]]:
            return None, "HEADING_ACTION_DIFFERS_AFTER_REPARSE"
        draft = trial["text"]
        adjacent = verify(
            current,
            draft,
            source_sha256=version,
            patches=[patch | {"start": left, "end": right}],
            queries=[query],
        )
        if adjacent["status"] != "PASS":
            return None, adjacent["status"]
    to_origin = verify(
        original,
        draft,
        source_sha256=fingerprint(original),
        patches=sorted([*applied, patch], key=lambda p: p["start"]),
        queries=[query],
    )
    if to_origin["status"] != "PASS":
        return None, to_origin["status"]
    return draft, "PASS"


def trace(item):
    original = current = item["source"]
    heading = item["heading_patch"]
    preferred = item["split_patch"]["start"]
    patches = [
        {"start": r.start, "end": r.end, "before": r.before, "after": r.after}
        for r in variants(original, fmt="markdown", maximum=12)
        if not heading["start"] <= r.start <= heading["end"]
    ]
    patches.sort(key=lambda r: (r["start"] != preferred, r["start"]))
    applied = []
    history = []
    snapshots = [original]
    for patch in [heading, *patches]:
        candidate, reason = apply_step(original, current, item["query"], patch, applied)
        history.append({"reason": reason, "original_start": patch["start"]})
        if candidate is not None:
            if candidate == current:
                raise ValueError("accepted source change was a no-op")
            current = candidate
            applied.append(patch)
            snapshots.append(current)
            if len(applied) == 5:
                break
    results = {}
    for budget in CHECKPOINTS:
        steps = min(budget, len(applied))
        snapshot = snapshots[steps]
        ctx, cost = ranked(snapshot, item["rivals"], item["query"], 512)
        results[str(budget)] = {
            "executed": steps,
            "literal_evidence_visible": any(
                part["role"] == "target" and item["anchor"] in part["text"]
                for part in ctx
            ),
            "tokens": cost,
            "source_sha256": fingerprint(snapshot),
        }
    return {"checkpoints": results, "history": history}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("corpus", "probes", "rivals", "four_arm", "out"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--aggregate", type=Path)
    args = parser.parse_args()
    data, queries, rivals, parents = (
        json.loads(file.read_text(encoding="utf8"))
        for file in (args.corpus, args.probes, args.rivals, args.four_arm)
    )
    rival_by_topic = {r["sector"]: r["peers"][:5] for r in rivals}
    docs = {r["family"]: r for r in data}
    choices = {}
    for r in sorted(queries, key=lambda q: fingerprint(q["family"] + "/" + q["text"])):
        if r["split"] == "held_out":
            choices.setdefault(r["family"], r)
    jobs = []
    for lane in parents:
        family = lane["family"]
        original = docs[family]["research_text"]
        query = choices[family]
        a, b = query["answer_scope"]
        if fingerprint(original) != lane["measured"]["NONE"]["draft_sha256"]:
            raise ValueError("natural four-arm source changed")
        jobs.append(
            {
                "family": family,
                "source": original,
                "query": query["text"],
                "anchor": original[a:b].split("。", 1)[0].strip(),
                "rivals": rival_by_topic[lane["sector"]],
                "heading_patch": lane["heading_patch"],
                "split_patch": lane["split_patch"],
            }
        )
    ledger = run_items(jobs, args.out, "NATURAL_SEQUENCE_FIXED_ORDER_V1", trace)
    rows = [r["result"] for r in ledger["jobs"].values() if r["status"] == "COMPLETED"]
    totals = {}
    for step in ("1", "3", "5"):
        totals[step] = {
            "exact_steps_reached": sum(
                r["checkpoints"][step]["executed"] == int(step) for r in rows
            ),
            "direction_relative_to_original": dict(
                Counter(
                    str(
                        int(r["checkpoints"][step]["literal_evidence_visible"])
                        - int(r["checkpoints"]["0"]["literal_evidence_visible"])
                    )
                    for r in rows
                )
            ),
        }
    result = {
        "assigned_independent_families": len(jobs),
        "completed_families": len(rows),
        "per_step_checkpoints": totals,
        "stops": dict(Counter(proc["reason"] for r in rows for proc in r["history"])),
        "algorithm": "source-ordered try-next on recompiled valid transitions",
        "capsule_source": "BUILD-196 four-arm eligible subset",
        "new_production_writes": 0,
        "generation_or_platform_lift": None,
    }
    store(args.out / "aggregate.json", result)
    if args.aggregate:
        store(args.aggregate, result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
