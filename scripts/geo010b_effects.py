"""Independent grouped effects for 010B score table."""

import argparse
import csv
import json
import random
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[1] / "research/results/core-research010b"
NA = "UNKNOWN"


def load():
    with (ROOT / "scores.csv").open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def effect(rows, arm):
    d = {(r["family"], r["q"], r["arm"]): r for r in rows}
    families = sorted({r["family"] for r in rows})
    vals = []
    records = []
    for k in families:
        ds = []
        for q in "12":
            b = d.get((k, q, "B"))
            t = d.get((k, q, arm))
            if not b or not t or b["status"] != "complete" or t["status"] != "complete":
                ds = []
            else:
                ds.append(int(t["strict"]) - int(b["strict"]))
        if len(ds) == 2:
            records.append({"family": k, "delta": fmean(ds)})
            vals.append(fmean(ds))
    if not vals:
        return records, {"n": 0, "pp": NA}
    rng = random.Random(10107)
    boot = sorted(100 * fmean(rng.choices(vals, k=len(vals))) for _ in range(2000))
    return records, {
        "n": len(vals),
        "positive": sum(x > 0 for x in vals),
        "negative": sum(x < 0 for x in vals),
        "zero": vals.count(0),
        "pp": 100 * fmean(vals),
        "ci": [boot[49], boot[1949]],
        "any_harm": fmean(
            min([r["delta"] for r in records if r["family"] == k], default=0) < 0
            for k in [r["family"] for r in records]
        ),
    }


def main(write=False):
    rows = load()
    out = {}
    for arm in "SN":
        rec, stats = effect(rows, arm)
        out[arm] = stats
        if write:
            with (ROOT / (arm + "_families.csv")).open(
                "w", encoding="utf8", newline=""
            ) as f:
                w = csv.DictWriter(
                    f, fieldnames=["family", "delta"], lineterminator="\n"
                )
                w.writeheader()
                w.writerows(rec)
    if write:
        (ROOT / "family_effects.json").write_text(
            json.dumps(out, indent=2) + "\n", encoding="utf8"
        )
    print(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    main(p.parse_args().export)
