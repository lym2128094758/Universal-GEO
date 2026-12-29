"""Public-only independent arithmetic. No inference inputs or article bodies."""

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path


def verify(h):
    def table(name):
        with (h / (name + ".csv")).open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    def counts(rows, fields):
        x = Counter(tuple(r[k] for k in fields) for r in rows)
        if len(x) != len(rows):
            raise ValueError("duplicate identity")

    def yes(x):
        return int(x == "True")

    q = table("questions")
    counts(q, ["id", "q"])
    assert len(q) == 600 and all(
        (r["status"] == "FULLY_SUPPORTED") == bool(yes(r["full"])) for r in q
    )
    answered = Counter(r["group"] for r in q if yes(r["full"]))
    assert answered == {"dev48": 3, "history152": 1, "external100": 4}
    blind = table("blind")
    counts(blind, ["model", "id", "query"])
    votes = defaultdict(list)
    for r in blind:
        if yes(r["stable"]):
            votes[(r["id"], r["query"])].append(r["original_new_ab"])
    both = [v for v in votes.values() if len(v) == 2]
    assert len(both) == 12 and not any(x == y for x, y in both)
    risk = table("risk-ledger")
    counts(risk, ["id"])
    summary = Counter((r["label"], r["routed"]) for r in risk)
    assert (
        len(risk) == 3352
        and summary["danger", "AUTO_PASS"] == 0
        and summary["safe", "AUTO_PASS"] == 286
        and summary["safe", "HARD_BLOCK"] == 165
    )
    rows = table("edit-families")
    assert len(rows) == 200 and sum(int(r["proposals"]) for r in rows) == 437
    assert sum(int(r["eligible"]) for r in rows) == 0
    b = table("browser")
    assert len(b) == 39 and sum(yes(r["saved"]) for r in b if yes(r["natural"])) == 17
    a = table("trial-arms")
    counts(a, ["id", "arm"])
    assert len(a) == 1100
    raw = table("tier2")
    counts(raw, ["id", "query", "arm", "phase"])
    assert len(raw) == 480
    seen = {}
    out = {}
    for r in raw:
        key = r["request"]
        v = tuple(
            r[k] for k in ("status", "A", "V", "strict", "K", "reference_in_target")
        )
        assert seen.setdefault(key, v) == v
        assert (r["strict"] == "") == (r["status"] != "complete")
        if r["strict"] == "1":
            assert r["A"] == r["V"] == r["K"] == r["reference_in_target"] == "1"
    for s in table("trial-summary"):
        arm = s["arm"]
        xs = [x for x in a if x["arm"] == arm]
        assert len(xs) == 100 and all(
            x["before"] == x["after"] and not yes(x["retained"]) for x in xs
        )
        for name in [
            "before",
            "after",
            "retained",
            "produced",
            "opportunity",
            "eligible_pool",
        ]:
            assert sum(
                int(x[name]) if name in {"before", "after"} else yes(x[name])
                for x in xs
            ) == int(s[name])
        assert (
            int(s["win"]) == int(s["loss"]) == 0
            and int(s["tie"]) == 100
            and float(s["p"]) == 1
        )
        if arm == "B9":
            continue
        subset = [r for r in raw if r["arm"] == arm and r["phase"] == "text"]
        assert len(subset) == 24
        control = {
            (r["id"], r["query"]): r
            for r in raw
            if r["arm"] == "G00" and r["phase"] == "text"
        }
        pairs = [
            int(x["strict"]) - int(control[x["id"], x["query"]]["strict"])
            for x in subset
            if x["strict"] and control[x["id"], x["query"]]["strict"]
        ]
        out[arm] = {
            "positions": len(subset),
            "observed": sum(bool(x["strict"]) for x in subset),
            "strict": sum(x["strict"] == "1" for x in subset),
            "paired": len(pairs),
            "wins": pairs.count(1),
            "losses": pairs.count(-1),
            "ties": pairs.count(0),
        }
        assert all(
            r["request"] == control[r["id"], r["query"]]["request"]
            for r in raw
            if r["arm"] == arm and r["phase"] == "final"
        )
    return {
        "questions": len(q),
        "proofs": dict(answered),
        "history_drafts": 437,
        "new_eligible": 0,
        "unique_risks": len(risk),
        "browser": len(b),
        "independent_families": 100,
        "unique_requests": len(seen),
        "valid": sum(x[0] == "complete" for x in seen.values()),
        "raw": out,
    }


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1])), indent=2))
