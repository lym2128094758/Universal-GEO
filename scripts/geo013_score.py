"""Post-collection only. Never export answers, questions, source text or raw keys."""

import argparse
import csv

from scripts import geo009_score as scoring
from scripts.geo010_collect import PANEL
from scripts.geo010_score import indicators
from scripts.geo013_run import NA, OUT, WORK, cached, check, frozen, old, public

FIELDS = [
    "valid",
    "ids",
    "residue",
    "empty",
    "source_empty",
    "target_located",
    "ref_link",
    "format_only",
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
]


def export(batch):
    check((WORK / (batch + "-done.json")).is_file(), "not collected")
    jobs = frozen(batch)
    docs = {d["id"]: d for d in scoring.verify_inputs(PANEL)}
    raw = scoring.source(PANEL)
    upstream = scoring.load_metrics(
        PANEL.parents[1] / "GEO-REAL-001/BUILD-125/07_compute_visibility_metrics.py"
    )["parse_answer_metrics"]
    rows = []
    aliases = {}
    answers = {}
    for j in jobs:
        k = j["family"]
        i = j["q"]
        response = cached(j)
        status = response["status"] if response else "missing"
        row = public(j)
        comp = tuple(
            (n, d, j["parts"][str(n)]) for n, d in enumerate(j["owners"], 1) if d != k
        )
        code = aliases.setdefault(comp, len(aliases) + 1)
        labels = dict.fromkeys(FIELDS, NA)
        same = NA
        if status == "complete":
            refs = scoring.answer_key(raw, docs[k]["text"], docs[k]["questions"][i - 1])
            check(refs, "missing reference")
            labels = indicators(j, response, refs, upstream)
            check(set(labels) == set(FIELDS), "labels")
            a = response["parsed"]["answer"]
            key = k, j["arm"], i
            if j["body"] == "O":
                answers[key] = a
            elif key in answers:
                same = int(a == answers[key])
        rows.append(
            {
                **row,
                "competition": code,
                "status": status,
                "same_answer": same,
                "tokens": (response.get("usage") or {}).get("total_tokens", 0)
                if response
                else 0,
                **labels,
                "semantic_support": NA,
                "causal_use": NA,
            }
        )
    with (OUT / (batch + "-scores.csv")).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(
        len(rows),
        sum(r["status"] == "complete" for r in rows),
        sum(r["tokens"] for r in rows if not r["reuse"]),
    )
    old.space(WORK)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", choices=["first", "second"])
    export(parser.parse_args().batch)
