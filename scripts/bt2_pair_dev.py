"""Same-pool developer comparison over frozen observed FIX requests."""

import sys
from collections import Counter
from pathlib import Path

from geo.studio.bt2_engine import preview
from geo.studio.bt2_select import policies
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.v4_trial import designs


def audit(folder, out):
    rows = []
    for d in designs(folder)[:48]:
        k = d["id"]
        z = preview(
            d["text"],
            d["questions"],
            article_id=k,
            external=read(folder / "ordinary" / (k + ".json")),
        )
        decisions, diag = policies(z, k)
        rr = {r["id"]: r for r in z["candidates"]}
        history = read(folder / "chosen" / (k + ".json"))["versions"]
        result = read(folder / "qwen25_15b" / (k + ".json"))
        lookup = {history[r["arm"]]: r for r in result if r["role"] == 0}
        for arm, i in decisions.items():
            r = rr[i]
            observed = lookup.get(r["text"])
            rows.append(
                {
                    "family": k,
                    "arm": arm,
                    "id": i,
                    "op": r["operation"],
                    "changed": int(r["text"] != d["text"]),
                    "substantive": int(r["substantive"]),
                    "predicted": diag.get("predictions", {}).get(i, {}).get("rank"),
                    "supported": int(i in diag.get("supported_fixed", [])),
                    "mean": r["expected"]
                    if "expected" in r
                    else sum(r["scores"]) / len(r["scores"]),
                    "measured": int(observed is not None),
                    "adopted": observed["adopted"] if observed else None,
                }
            )
        print(k, flush=True)
    write(out / "bt10-pairs.csv", rows)
    count = Counter((r["arm"], r["changed"], r["measured"]) for r in rows)
    print(len(rows), sum(r["measured"] for r in rows), dict(count))


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
