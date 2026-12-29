"""Count candidate slots exactly once per family from the public eligibility ledger."""

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path


def recount(path, panel):
    def load(suffix):
        with (path / (panel + suffix)).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    families = defaultdict(dict)
    for r in load("-pool.csv"):
        key = r["family"]
        if r["slot"] in families[key]:
            raise ValueError("duplicate slot")
        families[key][r["slot"]] = r
    roster = load(".csv")
    if len(roster) != len(families) or len({r["family"] for r in roster}) != len(
        families
    ):
        raise ValueError("family mismatch")
    edits = Counter()
    selected = Counter()
    hist = Counter()
    for row in roster:
        slots = families[row["family"]]
        winners = [r for r in slots.values() if int(r["chosen"])]
        if len(winners) != 1 or winners[0]["operation"] != row["selected"]:
            raise ValueError("selection mismatch")
        if int(row["raw"]) != len(slots):
            raise ValueError("raw count mismatch")
        selected[row["selected"]] += 1
        count = 0
        for r in slots.values():
            if not int(r["rankable"]):
                if r["slot"] != "noop" and int(r["chosen"]):
                    raise ValueError("unranked choice")
                continue
            if r["level"] != "3" or r["wp"] != "1" or r["gate"] != "PASS":
                raise ValueError("qualification drift")
            if r["slot"] != "noop" and int(r["substantive"]):
                edits[r["operation"]] += 1
                count += 1
        if count != int(row["substantive"]):
            raise ValueError("family count")
        hist[count] += 1
    results = {
        "families": len(families),
        "one": len(families) - hist[0],
        "two": len(families) - hist[0] - hist[1],
        "selected": dict(selected),
        "operations": dict(edits),
    }
    report = json.loads((path / (panel + "-summary.json")).read_bytes())
    if any(report[k] != v for k, v in results.items()):
        raise ValueError("published totals differ")
    return results


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name in ("dev48", "review152"):
        print(recount(root, name))
