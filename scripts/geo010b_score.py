"""010B anonymous natural retrieval scoring and paired effects."""

import argparse
import csv
import json
from collections import Counter
from statistics import fmean

from scripts import geo009_score as r1
from scripts.geo010_collect import PANEL
from scripts.geo010_score import indicators
from scripts.geo010b_run import OUT, frozen, home, old

NA = "UNKNOWN"


def score(write=False):
    jobs = frozen()
    docs = {d["id"]: d for d in r1.verify_inputs(PANEL)}
    raw = r1.source(PANEL)
    upstream = r1.load_metrics(
        PANEL.parents[1] / "GEO-REAL-001/BUILD-125/07_compute_visibility_metrics.py"
    )["parse_answer_metrics"]
    rows = []
    for j in jobs:
        base = home(j)
        p = base / (j["key"] + ".json")
        if not p.exists():
            continue
        response = old.validate_cached(old.read(p), j["spec"])
        d = docs[j["family"]]
        refs = r1.answer_key(raw, d["text"], d["questions"][j["q"] - 1])
        old.require(refs, "reference")
        x = (
            indicators(j, response, refs, upstream)
            if response["status"] == "complete"
            else {
                "valid": NA,
                "ids": NA,
                "residue": NA,
                "empty": NA,
                "source_empty": NA,
                "target_located": NA,
                "ref_link": NA,
                "format_only": NA,
                **{
                    k: NA
                    for k in (
                        "match",
                        "located",
                        "strict",
                        "target_cited",
                        "share",
                        "chars",
                        "word",
                        "position",
                        "citations",
                        "clean_chars",
                    )
                },
            }
        )
        rows.append(
            {
                "family": j["family"],
                "q": j["q"],
                "arm": j["arm"],
                "request": j["key"],
                "used": j["used"],
                "sources": len(j["parts"]),
                "target_in": int(bool(j["target"])),
                "status": response["status"],
                "tokens": (response.get("usage") or {}).get("total_tokens", 0),
                **x,
            }
        )
    path = OUT / "scores.csv"
    if write:
        with path.open("w", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    old.require(len({r["request"] for r in rows}) == len(rows), "duplicate score")
    print(Counter((r["arm"], r["status"]) for r in rows), len(rows))
    return rows


def effects(rows, write=False):
    d = {(r["family"], str(r["q"]), r["arm"]): r for r in rows}
    families = sorted({r["family"] for r in rows})
    report = {}
    for arm in "SN":
        vals = []
        for k in families:
            for q in "12":
                b = d.get((k, q, "B"))
                t = d.get((k, q, arm))
                if b and t and b["status"] == t["status"] == "complete":
                    vals.append(int(t["strict"]) - int(b["strict"]))
        report[arm] = {
            "n": len(vals),
            "positive": sum(x > 0 for x in vals),
            "negative": sum(x < 0 for x in vals),
            "zero": vals.count(0),
            "pp": 100 * fmean(vals) if vals else NA,
        }
    path = OUT / "effects.json"
    if write:
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(report)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    rows = score(p.parse_args().export)
    effects(rows, p.parse_args().export)
