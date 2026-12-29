"""Measure actual edit and eligibility coverage on frozen historical development input."""

import sys
from collections import Counter
from pathlib import Path

from geo.studio.bt2_engine import preview
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.v4_trial import designs


def development(root, out):
    rows = []
    counts = Counter()
    docs = designs(root)[:48]
    for d in docs:
        r = preview(
            d["text"],
            d["questions"],
            article_id=d["id"],
            external=read(root / "ordinary" / (d["id"] + ".json")),
        )
        ids = {x["id"]: x for x in r["candidates"]}
        eligible = [x for x in r["candidates"] if x["rankable"] and x["id"] != "noop"]
        chosen = ids[r["selected_id"]]
        row = {
            "family": d["id"],
            "raw": len(ids),
            "byte": r["dedup"]["byte"],
            "normalized": r["dedup"]["normalized"],
            "component_rows": sum(bool(x.get("component_ids")) for x in ids.values()),
            "ranked": len(eligible),
            "substantive": sum(x["substantive"] for x in eligible),
            "changed": int(chosen["text"] != d["text"]),
            "selected": chosen["operation"],
        }
        rows.append(row)
        for x in r["candidates"]:
            counts[x["operation"], "generated"] += 1
            counts[x["operation"], "rankable"] += x["rankable"]
            counts[x["operation"], "chosen"] += x["id"] == r["selected_id"]
        print(d["id"], row["substantive"], row["selected"], flush=True)
    write(out / "bt09-development.csv", rows)
    write(
        out / "bt09-exposure.csv",
        [
            dict(op=k, **{m: counts[k, m] for m in ("generated", "rankable", "chosen")})
            for k in sorted({k for k, m in counts})
        ],
    )
    print(
        "families",
        len(rows),
        "at least one or two substantive",
        [sum(r["substantive"] >= j for r in rows) for j in (1, 2)],
    )


if __name__ == "__main__":
    development(*map(Path, sys.argv[1:]))
