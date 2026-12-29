"""BT004 B10/C09 replay. Private text stays beneath the supplied local run root."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.bt4_edits import generate
from geo.studio.bt4_plan import (
    _anchors,
    _key,
    _objective,
    _proof_projection,
    _scores,
    plan,
)
from geo.studio.bt4_proof import current_graph, trusted_graph, verify_edit
from geo.studio.core002_patch import check, replay

METHODS = ("fixed_answer", "single", "greedy", "rolling", "beam", "exact")
PAIRS = (
    ("extract", "move"),
    ("direct_answer", "qa_block"),
    ("table", "condition_bind"),
    ("term_normalize", "entity_disambiguate"),
    ("self_contained", "source_bind"),
    ("audience_scope", "exception_scope"),
    ("list", "step_reorder"),
)
UNAVAILABLE = {
    "term_normalize": "NO_APPROVED_TERMINOLOGY_DICTIONARY",
    "audience_scope": "NO_INDEPENDENT_POPULATION_SCOPE_PROJECTOR",
    "step_reorder": "NO_SOURCE_AUTHORIZED_STEP_PERMUTATION",
}
PATHS = {"original": "", "A": "A", "B": "B", "AB": "AB", "BA": "BA"}


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")


def table(path, rows):
    with path.open("w", encoding="utf8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def trial(d, ops):
    t = s = d["text"]
    qs = d["questions"]
    steps = []
    rows = d["rows"]
    result = {"executed": False, "reason": None, "steps": steps, "delta": None}
    for mode in ops:
        if mode in UNAVAILABLE:
            return result | {"reason": UNAVAILABLE[mode]}
        if rows[0]["reasons"]:
            return result | {"reason": "GRAPH_OR_GRANT"}
        drafted = [r for r in rows if r["mechanism"] == mode]
        if not drafted:
            return result | {"reason": "NO_APPLICABLE_SOURCE_SPAN"}
        candidates = [
            r
            for r in drafted
            if r["eligible"] and r["state"] == "AUTO_PASS" and r["restored"]
        ]
        if not candidates:
            return result | {
                "reason": "REVIEW_ONLY"
                if any(r["state"] == "REVIEW_REQUIRED" for r in drafted)
                else "HARD_BLOCK"
            }
        # First eligible in deterministic source-generator order, no result peeking.
        r = candidates[0]
        u = r["text"]
        if _key(u) in {_key(s), _key(t)}:
            return result | {"reason": "CYCLE"}
        p = verify_edit(
            t,
            u,
            mode=mode,
            spans=r["spans"],
            questions=r["questions"],
            evidence=r["evidence"],
        )
        if p["state"] != "AUTO_PASS" or replay(u, p["journal"], undo=True) != t:
            return result | {"reason": "STEP_PROOF"}
        route = [*steps, r]
        gate, _why, wp = check(s, u, [q for row in route for q in row["questions"]])
        if gate != "PASS" or wp != "PASS":
            return result | {"reason": "CUMULATIVE_GATE"}
        projection = _proof_projection(u, route)
        if projection is None or not trusted_graph(u, current_graph(u, qs)):
            return result | {"reason": "LOST_GRANT_OR_ANSWER"}
        fresh = current_graph(projection, qs)
        if not trusted_graph(projection, fresh):
            return result | {"reason": "LOST_GRANT_OR_ANSWER"}
        before = _anchors(s, current_graph(s, qs))
        after = _anchors(projection, fresh)
        if any(
            a and (a != b or not all(x in u for x in a))
            for a, b in zip(before, after, strict=True)
        ):
            return result | {"reason": "ORIGINAL_EVIDENCE_DRIFT"}
        steps.append(r)
        t = u
        rows = generate(t, qs)
    if steps:
        if not any(before):
            return result | {
                "executed": True,
                "reason": "NO_MEASURABLE_QUESTION",
                "final": t,
            }
        score = _objective(_scores(t, qs, before), _scores(s, qs, before), len(steps))
    else:
        score = 0
    return result | {"executed": True, "final": t, "reason": "EXECUTED", "delta": score}


def classify(arms):
    a, b, ab, ba = [arms[k] for k in ("A", "B", "AB", "BA")]
    if ab["executed"] and not b["executed"] or ba["executed"] and not a["executed"]:
        return "PRECONDITION"
    if not (a["executed"] and b["executed"]):
        return "NOT_IDENTIFIABLE"
    if ab["executed"] != ba["executed"]:
        return "ORDER_FEASIBILITY"
    if not ab["executed"]:
        return "CONFLICT"
    if any(v["delta"] is None for v in (a, b, ab, ba)):
        return "UNMEASURED"
    if ab["final"] != ba["final"]:
        return "ORDER_DIFFERENCE"
    gap = ab["delta"] - a["delta"] - b["delta"]
    if abs(gap) < 1e-9:
        return "ADDITIVE"
    return "SYNERGY" if gap > 0 else "SUBSTITUTION"


def run(root, public):
    source = next(root.glob("12_*/v2-history.jsonl"))
    p19 = next(root.glob("19_*"))
    p26 = next(root.glob("26_*"))
    docs = [json.loads(line) for line in source.read_text(encoding="utf8").splitlines()]
    if len(docs) != 200 or len({d["id"] for d in docs}) != 200:
        raise ValueError("EXPECTED_200_UNIQUE")
    arms = []
    methods = []
    classifications = Counter()
    with (p26 / "orders-private.jsonl").open("w", encoding="utf8") as local:
        for ordinal, d in enumerate(docs, 1):
            for i, (a, b) in enumerate(PAIRS, 1):
                links = {"A": a, "B": b}
                outcomes = {
                    name: trial(d, [links[m] for m in seq])
                    for name, seq in PATHS.items()
                }
                outcome = classify(outcomes)
                classifications[outcome] += 1
                local.write(
                    json.dumps(
                        {
                            "family": d["id"],
                            "pair": i,
                            "classification": outcome,
                            "arms": outcomes,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                for name, r in outcomes.items():
                    arms.append(
                        {
                            "family": ordinal,
                            "pair": i,
                            "arm": name,
                            "steps": len(r["steps"]),
                            "executed": int(r["executed"]),
                            "reason": r["reason"],
                            "delta": r["delta"],
                            "outcome": outcome,
                        }
                    )
    table(p26 / "orders-paths.csv", arms)
    with (p19 / "orders-plans.jsonl").open("w", encoding="utf8") as local:
        for ordinal, d in enumerate(docs, 1):
            for method in METHODS:
                result = plan(d["text"], d["questions"], strategy=method)
                local.write(
                    json.dumps({"id": d["id"], "plan": result}, ensure_ascii=False)
                    + "\n"
                )
                methods.append(
                    {
                        "family": ordinal,
                        "method": method,
                        "changed": int(result["changed"]),
                        "steps": result["round_count"],
                        "explored": result["explored_states"],
                        "objective": result["objective"],
                        "truncated": int(result["truncated"]),
                    }
                )
            if ordinal % 25 == 0:
                print("completed", ordinal, flush=True)
    table(p19 / "orders-planners.csv", methods)
    # Controlled operation checks are kept physically separate from natural outcomes.
    example = "背景介绍。甲馆位于长沙。乙馆位于上海。丙馆位于南京。"
    qs = ["甲馆位于哪里？", "乙馆位于哪里？", "丙馆位于哪里？"]
    controls = [plan(example, qs, strategy=m) for m in METHODS]
    dump(p19 / "orders-controlled-only.json", controls)
    assert len(arms) == 7000 and len(methods) == 1200
    counts = {
        "scope": "historical 200 only",
        "pairs": PAIRS,
        "article_pairs": len(docs) * len(PAIRS),
        "paths": len(arms),
        "nonbaseline_executed": sum(
            r["executed"] for r in arms if r["arm"] != "original"
        ),
        "reasons": Counter(r["reason"] for r in arms),
        "outcome": classifications,
        "planning_runs": len(methods),
        "changed": sum(r["changed"] for r in methods),
        "multi_step": sum(r["steps"] >= 2 for r in methods),
        "selection": "first eligible by stable generation order, no tuning",
        "missing": UNAVAILABLE,
        "retrieval": "local two-engine proxy, not citation",
        "controlled_only": [
            {
                "method": r["strategy"],
                "steps": r["round_count"],
                "edges": r["explored_states"],
                "objective": r["objective"],
            }
            for r in controls
        ],
    }
    dump(p26 / "orders-summary.json", counts)
    dump(
        p19 / "orders-manifest.json",
        {
            "artifacts": {
                p.name: fingerprint(p.read_text(encoding="utf8"))
                for p in (
                    source,
                    p19 / "orders-plans.jsonl",
                    p26 / "orders-private.jsonl",
                )
            },
            "normalization": "UTF-8 universal newlines, SHA-256",
        },
    )
    if public is not None:
        public.mkdir(parents=True, exist_ok=True)
        table(public / "orders-paths.csv", arms)
        table(public / "orders-planners.csv", methods)
        dump(public / "orders-summary.json", counts)
    print(json.dumps(counts))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
