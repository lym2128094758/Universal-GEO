"""Check exact source/qualifier positions and descriptive structure in held-constant texts."""

import argparse
import re
from pathlib import Path
from statistics import mean

from scripts.bt2_environment import NATURAL, make_variants, token_count
from scripts.engine_v2_width import write
from scripts.fix001_panorama_review import chosen
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash


def spans(body, needle):
    if not needle:
        return ()
    return tuple(m.span() for m in re.finditer(re.escape(needle), body))


def distance(a, b):
    if not a or not b:
        return None
    return min(max(0, x - w, z - y) for x, y in a for z, w in b)


def structure(body, ref, subject):
    fact = spans(body, ref["fact"])
    evidence = spans(body, subject)
    query = spans(body, ref["query"])
    marks = [spans(body, c) for c in ref.get("qualifiers", ())]
    gaps = [distance(fact, m) for m in marks]
    sentences = [x.strip() for x in re.split(r"(?<=[。！？])|\n+", body) if x.strip()]
    units = [token_count(x) for x in sentences]
    return {
        "document_units": token_count(body),
        "paragraphs": len(re.split(r"\n\s*\n", body)),
        "sentences_or_nonempty_lines": len(sentences),
        "mean_sentence_units": mean(units) if units else None,
        "max_sentence_units": max(units, default=0),
        "exact_repeat_lines": len(sentences) - len(set(sentences)),
        "fact_copies": len(fact),
        "query_copies": len(query),
        "subject_copies": len(evidence),
        "query_fact_chars": distance(query, fact),
        "subject_fact_chars": distance(evidence, fact),
        "qualifier_fact_max_chars": max(gaps) if gaps and None not in gaps else None,
        "qualifier_supplied": len(marks),
        "qualifier_literal": sum(bool(i) for i in marks),
    }


def run(fix, out):
    p = next(fix.glob("17_*"))
    records = read(p / "protocol-v2-r1.json")["inputs"]
    assert all(file_hash(p / "sealed" / k) == h for k, h in records.items())
    docs = read(p / "sealed/design.json")
    refs = read(p / "sealed/hidden-local.json")
    rows = []
    for d in docs:
        k = d["id"]
        if k not in NATURAL:
            continue
        selected = chosen(p, k)
        variants = make_variants(d, selected)
        s = next(
            (
                r
                for r in selected["preview"]["candidates"]
                if r["eligible"] and r["operation"] == "E06"
            ),
            None,
        )
        subject = s["proof"]["binding"][0].get("subject") if s is not None else None
        assert not subject or subject in d["text"]
        for part in ("design", "hidden"):
            for q, ref in enumerate(refs[k][part][:2]):
                for arm, t in variants.items():
                    rows.append(
                        {
                            "family": k,
                            "arm": arm,
                            "role": f"{part}{q}",
                            **structure(t, ref, subject),
                        }
                    )
    write(out / "bt11-layout.csv", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("historical_fix", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    run(a.historical_fix, a.output)
