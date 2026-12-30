"""Freeze visible-only research decisions before opening any additional outcomes."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from time import monotonic

from geo.application.unified_competition import CONTROLS
from geo.experiments.geo006_eligibility import SPLIT, eligibility
from geo.experiments.geo006_scoring import score, visible_rivals
from scripts.geo001_recount import OUT, ROOT, digest, read, require, rows, write
from scripts.geo006_audit import R2, material
from scripts.review001_verify import IDS
from scripts.run_geo001_round1 import save

RULES = (
    "scripts/geo006_decide.py",
    "scripts/geo006_audit.py",
    "src/geo/experiments/geo006_eligibility.py",
    "src/geo/experiments/geo006_scoring.py",
    "src/geo/application/unified_competition.py",
    "scripts/bt5_env.py",
    "src/geo/studio/review001.py",
    "src/geo/studio/bt5_workbench.py",
    "research/results/geo001-round1/pool.csv",
    "research/results/geo001-round2/identities.csv",
)
NUM = ["S0", "S1", "S2", "S3", "S4", "S5", "score"]
UNKNOWN = "UNKNOWN"


def seal(path, data):
    if path.exists():
        require(read(path) == data, "frozen file drift")
        return
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def protocol():
    return {
        "version": "geo006-1",
        "base": "80ebeae",
        "designer": "003a395",
        "answers_max_including_retries": 21,
        "panel": "REVIEW001-160",
        "visible_questions": 2,
        "rivals": 2,
        "platform": "GE-02",
        "context_tokens": 256,
        "answer_tokens": 320,
        "draft_tokens": 0,
        "edits": [120, 6],
        "arms": {
            "A": ["prior", "S0"],
            "B": ["prior", "score"],
            "C": ["shadow", "S0"],
            "D": ["shadow", "score"],
        },
        "objective": "positive score only, minimum cost, stable ordinal, otherwise ORIGINAL via NO_OP",
        "paired": "all original twelve qualified proposals plus nine corresponding originals, deduplicate full request",
        "pin_lf": {
            f: list(
                __import__("hashlib")
                .sha256((ROOT / f).read_bytes().replace(b"\r\n", b"\n"))
                .digest()
            )
            for f in RULES
        },
    }


def choose(g, arm):
    """Original always competes at zero. Blocked or unmeasured drafts never compete."""
    require(arm in ("A", "B", "C", "D"), "unknown arm")
    gate = "prior" if arm in "AB" else "shadow"
    metric = "S0" if arm in "AC" else "score"
    (original,) = [x for x in g if x["method"] == "ORIGINAL"]
    eligible = [r for r in g if r["role"] == "STRATEGY" and int(r[gate])]
    scored = [r for r in eligible if r[metric] != UNKNOWN]
    positive = [r for r in scored if float(r[metric]) > 0]
    best = min(
        [original, *scored],
        key=lambda r: (
            -float(r[metric]),
            r is not original,
            int(r["cost"]),
            int(r["ordinal"]),
        ),
    )
    parents = {r["strategy"] for r in scored if r["operation"] != SPLIT}
    methods = parents | (
        {SPLIT} if any(r["operation"] == SPLIT for r in scored) else set()
    )
    reason = (
        "POSITIVE"
        if best is not original
        else "NO_ELIGIBLE"
        if not eligible
        else "UNKNOWN"
        if not scored
        else "NO_GAIN"
    )
    return {
        "family": original["family"],
        "arm_id": arm,
        "ordinal": int(best["ordinal"]),
        "body_id": best["body_id"],
        "method": best["method"],
        "operation": best["operation"],
        "score": best[metric],
        "reason": reason,
        "eligible": len(eligible),
        "scored": len(scored),
        "parents": len(parents),
        "mechanisms": len(methods),
        "bodies": len({r["body_id"] for r in scored}),
        "positive": len(positive),
        "changed": int(best is not original),
        "technical": "NOT_RUN",
        "delivery": "NOT_RUN",
    }


def replay_table(table):
    identity = {(x["family"], x["ordinal"]): x for x in rows(R2 / "identities.csv")}
    old = {(x["family"], x["ordinal"]): x for x in rows(OUT / "pool.csv")}
    groups = defaultdict(list)
    for r in table:
        k = r["family"], str(r["ordinal"])
        require(k in identity and k in old, "unbound decision")
        x = identity.pop(k)
        p = old.pop(k)
        require(
            r["method"] == p["method"]
            and r["role"] == x["arm_id"]
            and r["body_id"]
            == ("B" + x["body_id"] if x["body_id"] != UNKNOWN else UNKNOWN)
            and r["strategy"] == p["strategy"]
            and int(r["cost"]) == int(p["cost"])
            and str(r["prior"]) == x["eligible"],
            "identity mismatch",
        )
        if r["role"] == "STRATEGY":
            require(
                str(r["shadow"]) in ("0", "1") and int(r["prior"]) <= int(r["shadow"]),
                "shadow flag",
            )
            if int(r["shadow"]) > int(r["prior"]):
                require(
                    p["reason"] == "MISSING_PREREQUISITE:STR_CORE_0009:STR_CORE_0011"
                    and r["method"] == "FOCUS"
                    and r["operation"] == SPLIT
                    and int(r["witness"]) == 1
                    and r["qualification"] == "SHADOW_EXACT_SPLIT",
                    "invalid promotion",
                )
            if int(r["prior"]):
                require(float(r["S0"]) == float(p["score"]), "legacy score drift")
            if r["score"] != UNKNOWN and float(r["score"]) > 0:
                require(
                    r["scoring"] == "VISIBLE_GAIN"
                    and float(r["S4"]) >= 0
                    and float(r["score"]) == float(r["S3"]),
                    "unsafe benefit",
                )
        elif r["method"] == "ORIGINAL":
            require(
                float(r["score"]) == float(r["S0"]) == 0 and not int(r["cost"]),
                "original drift",
            )
        groups[k[0]].append(r)
    require(not old and not identity and set(groups) == set(IDS), "candidate omissions")
    picks = [choose(groups[k], a) for k in IDS for a in "ABCD"]
    prior = {x["family"]: x for x in rows(OUT / "families.csv")}
    require(
        all(
            x["method"]
            == (
                "ORIGINAL"
                if prior[x["family"]]["selected"] == "NO_OP"
                else prior[x["family"]]["selected"]
            )
            for x in picks
            if x["arm_id"] == "A"
        ),
        "prior choice drift",
    )
    return picks


def summarize(picks):
    result = {}
    for a in "ABCD":
        g = [x for x in picks if x["arm_id"] == a]
        require(len(g) == 160 and {x["family"] for x in g} == set(IDS), "arm size")
        result[a] = {
            "totals": {
                field: sum(int(x[field]) for x in g)
                for field in ("eligible", "scored", "positive", "changed", "bodies")
            },
            "families_ge1": {
                field: sum(int(x[field]) > 0 for x in g)
                for field in ("eligible", "scored", "positive")
            },
            "families_ge2": {
                field: sum(int(x[field]) >= 2 for x in g)
                for field in ("parents", "mechanisms", "bodies")
            },
            "methods": Counter(x["method"] for x in g),
            "retained": sum(int(x["changed"]) == 0 for x in g),
            "reasons": Counter(x["reason"] for x in g),
        }
    return result


def freeze(panel, receipts, work):
    work = work.resolve()
    require(not work.is_relative_to(ROOT) and work.is_dir(), "restricted destination")
    start = monotonic()
    proto = protocol()
    seal(R2 / "protocol.json", proto)
    data, groups = material(panel, receipts)
    identity = {
        (x["family"], int(x["ordinal"])): x for x in rows(R2 / "identities.csv")
    }
    table = []
    evidence = []
    pairs = []
    for k, (c, items) in groups.items():
        rivals = visible_rivals(c, data)
        for i, x in enumerate(items):
            h = identity[k, i]
            is_strategy = x.method not in CONTROLS
            gate = eligibility(c, x)
            measured = (
                score(c, x, competitors=rivals)
                if is_strategy or x.method == "ORIGINAL"
                else {}
            )
            if is_strategy:
                require(len(measured["questions"]) == 2, "question pair")
                for q in measured["questions"]:
                    evidence.append({"family": k, "ordinal": i, **q})
            if is_strategy and x.score is not None:
                pairs.append(
                    {
                        "family": k,
                        "ordinal": i,
                        "method": x.method,
                        "candidate_id": x.candidate_id,
                    }
                )
            table.append(
                {
                    "family": k,
                    "ordinal": i,
                    "role": h["arm_id"],
                    "body_id": "B" + h["body_id"]
                    if h["body_id"] != UNKNOWN
                    else UNKNOWN,
                    "method": x.method,
                    "strategy": x.strategy_id,
                    "operation": gate["operation"] if is_strategy else "CONTROL",
                    "prior": h["eligible"],
                    "shadow": int(gate["eligible"]),
                    "witness": int(bool(gate["proof"])),
                    "qualification": gate["reason"],
                    "cost": x.cost,
                    "scoring": measured.get("reason", "CONTROL_ONLY"),
                    **{
                        m: (measured[m] if measured.get(m) is not None else UNKNOWN)
                        for m in NUM
                    },
                }
            )
    require(protocol() == proto and len(pairs) == 12, "protocol changed during run")
    picks = replay_table(table)
    stats = summarize(picks)
    write(R2 / "offers.csv", table)
    write(R2 / "decisions.csv", picks)
    save(R2 / "visible.json", evidence)
    save(R2 / "arms.json", stats)
    names = [
        *RULES,
        *[
            "research/results/geo001-round2/" + f
            for f in (
                "protocol.json",
                "offers.csv",
                "visible.json",
                "decisions.csv",
                "arms.json",
            )
        ],
    ]
    lock = {
        "version": "geo006-1",
        "inputs": {name: digest(ROOT / name) for name in names},
        "selections": picks,
        "paired": pairs,
        "budget": 21,
    }
    seal(work / "selection-lock.json", lock)
    print(
        stats,
        "seconds",
        round(monotonic() - start, 3),
        "lock",
        digest(work / "selection-lock.json"),
    )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        freeze(*map(Path, sys.argv[1:]))
    else:
        require(read(R2 / "protocol.json") == protocol(), "pinned source changed")
        out = replay_table(rows(R2 / "offers.csv"))
        require(
            [{k: str(v) for k, v in x.items()} for x in out]
            == rows(R2 / "decisions.csv")
            and summarize(out) == read(R2 / "arms.json"),
            "aggregate drift",
        )
        print(summarize(out))
