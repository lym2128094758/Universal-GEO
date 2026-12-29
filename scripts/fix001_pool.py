"""Development-only qualification funnel. Do not read hidden outcomes here."""

import sys
from collections import Counter
from pathlib import Path

from geo.studio.fix001_pool import profile_pool
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.rd3_runner import freeze
from scripts.v4_trial import designs


def funnel(z):
    rows = z["candidates"]
    bodies = {r["variant_id"] for r in rows}
    edits = {r["variant_id"] for r in rows if r["eligible"] and r["variant_id"] != 0}
    meaningful = {r["variant_id"] for r in rows if r["eligible"] and r["substantive"]}
    winner = next(r for r in rows if r["id"] == z["selected_id"])
    return {
        "variants": len(bodies),
        "raw": len(rows),
        "edits": len(edits),
        "substantive": len(meaningful),
        "choice": winner["operation"],
        "changed": int(winner["variant_id"] != 0),
        "chosen_substantive": int(winner["substantive"]),
    }


def dev(root, out, n):
    rows = []
    ops = {}
    for x in designs(root)[:n]:
        if (out / "STOP").exists():
            return
        k = x["id"]
        p = out / "preview" / (k + ".json")
        if not p.exists():
            z = profile_pool(
                x["text"], x["questions"], external=read(root / "ordinary" / p.name)
            )
            freeze(p.parent, {p.name: z})
        z = read(p)
        assert z["original"] == x["text"] and z["questions"] == x["questions"]
        rows.append(dict(family=k, **funnel(z)))
        for r in z["candidates"]:
            a = ops.setdefault(r["operation"], Counter())
            a["calls"] += 1
            a["eligible"] += r["eligible"]
            a["selected"] += r["id"] == z["selected_id"]
        if len(rows) % 10 == 0:
            print(len(rows), flush=True)
    write(out / "fix06-development.csv", rows)
    write(out / "fix06-operations.csv", [dict(op=k, **v) for k, v in ops.items()])
    print(
        Counter(r["choice"] for r in rows),
        [
            sum(r[key] >= j for r in rows)
            for key in ("edits", "substantive")
            for j in (1, 2, 3)
        ],
    )


if __name__ == "__main__":
    dev(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
