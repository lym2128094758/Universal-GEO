"""Unseen-in-planning article families, diagnostics only. No hidden outcome access."""

import sys
from collections import Counter
from pathlib import Path

from geo.studio.engine_v4_plan import expanded, prove_break
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read


def run(base, out):
    counts = Counter()
    rows = []
    for d in read(next(base.glob("GEO-ENGINE-V3/18_*/sealed/design.json"))):
        counts[d["sector"]] += 1
        if not 5 <= counts[d["sector"]] <= 7:
            continue
        z = expanded(d["text"], d["questions"])
        valid = [r for r in z["candidates"] if r["operation"] == "seam"]
        r = next(x for x in z["candidates"] if x["id"] == z["selected_id"])
        assert all(
            prove_break(d["text"], s["text"], s["proof"]["position"]) for s in valid
        )
        rows.append(
            {
                "family": d["id"],
                "proven": len(valid),
                "selected": r["operation"],
                "worst": min(r["scores"]),
                "wp13": r["wp13"],
                "gate": r["gate"],
            }
        )
    write(out / "seams.csv", rows)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
