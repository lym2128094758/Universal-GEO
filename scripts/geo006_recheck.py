"""Post-audit restriction. Never replace the frozen protocol or original four arms."""

import sys
from collections import Counter, defaultdict
from pathlib import Path

from geo.experiments.geo006_guard import RULE, guarded
from scripts.geo001_recount import read, require, rows, write
from scripts.geo006_audit import R2, material
from scripts.geo006_decide import choose, summarize
from scripts.geo006_outcomes import verify
from scripts.review001_verify import IDS
from scripts.run_geo001_round1 import save


def recompute(table, panel, receipts):
    _, groups = material(panel, receipts)
    result = []
    for r in table:
        k = r["family"]
        i = int(r["ordinal"])
        c, items = groups[k]
        check = guarded(c, items[i])
        require(int(check["eligible"]) <= int(r["shadow"]), "audit cannot promote")
        result.append(
            {
                "family": k,
                "ordinal": i,
                "before": r["shadow"],
                "after": int(check["eligible"]),
                "reason": check["reason"],
                "rule": RULE,
                "proof_present": int(bool(check["proof"])),
            }
        )
    return result


def apply(table, audit):
    by = {(x["family"], str(x["ordinal"])): x for x in audit}
    require(len(audit) == len(table) == len(by), "guard coverage")
    result = []
    for r in table:
        key = r["family"], str(r["ordinal"])
        x = by.pop(key)
        require(
            x["rule"] == RULE
            and x["before"] == r["shadow"]
            and str(x["after"]) in ("0", "1")
            and int(r["prior"]) <= int(x["after"]) <= int(r["shadow"]),
            "recheck gate",
        )
        if r["method"] == "FOCUS" and int(x["after"]):
            require(
                int(x["proof_present"]) == 1
                and x["reason"] == "SHADOW_INDEPENDENT_SPLIT",
                "proof",
            )
        if int(x["after"]) != int(r["shadow"]):
            require(
                r["method"] == "FOCUS" and not int(x["proof_present"]),
                "unexpected exclusion",
            )
        result.append(r | {"shadow": str(x["after"]), "qualification": x["reason"]})
    return result


def run(paths=()):
    table, original = verify()
    audit = rows(R2 / "guard.csv") if not paths else recompute(table, *paths)
    clean = apply(table, audit)
    groups = defaultdict(list)
    for r in clean:
        groups[r["family"]].append(r)
    picks = [choose(groups[k], a) for k in IDS for a in "ABCD"]
    stats = summarize(picks)
    stats["exclusions"] = Counter(
        x["reason"] for x in audit if int(x["before"]) > int(x["after"])
    )
    stats["winner_changes"] = sum(
        x["body_id"] != y["body_id"] for x, y in zip(original, picks, strict=True)
    )
    if paths:
        write(R2 / "guard.csv", audit)
        write(R2 / "rechecked.csv", picks)
        save(R2 / "rechecked.json", stats)
    else:
        require(
            stats == read(R2 / "rechecked.json")
            and rows(R2 / "rechecked.csv")
            == [{k: str(v) for k, v in x.items()} for x in picks],
            "changed audit",
        )
    print(stats["exclusions"], stats["winner_changes"], stats["D"])
    return clean


if __name__ == "__main__":
    run(tuple(map(Path, sys.argv[1:])))
