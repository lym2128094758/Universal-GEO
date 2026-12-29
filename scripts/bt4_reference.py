"""Post-hoc checks on only the frozen CMRC projection, no decision imports."""

import sys
from pathlib import Path

from scripts.bt4_cohort import digest, normalize
from scripts.bt4_understanding import write_csv
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash


def score(o, hub):
    f = {p.name[:2]: p for p in o.glob("??_*") if p.is_dir()}
    p = o.parent / "GEO-REAL-001/raw/cmrc/squad-style-data/cmrc2018_train.json"
    m = read(f["31"] / "manifest.json")
    assert m["file_hash"] == file_hash(p)
    idx = {r["title_hash"]: r["id"] for r in m["titles"]}
    answers = {}
    for item in read(p)["data"]:
        k = idx.get(digest(normalize(item["title"])))
        if not k:
            continue
        for seg in item["paragraphs"]:
            for q in seg["qas"]:
                answers.setdefault((k, q["question"].strip()), set()).update(
                    a["text"] for a in q["answers"] if a["text"].strip()
                )
    rows = []
    for doc in read(f["31"] / "external.json"):
        k = doc["id"]
        s = doc["text"]
        for i, b in enumerate(read(f["05"] / "graphs" / (k + ".json"))["bindings"], 1):
            refs = answers[k, b["question"]]
            quote = [s[a:z] for a, z in b["minimal_evidence"]]
            rows.append(
                {
                    "id": k,
                    "q": i,
                    "reference_present": any(r in s for r in refs),
                    "proof": b["complete_proof"],
                    "contains_reference": b["complete_proof"]
                    and any(r in x for x in quote for r in refs),
                }
            )
    assert len(rows) == 200
    write_csv(f["10"] / "reference.csv", rows)
    write_csv(hub / "reference.csv", rows)
    n = sum(r["reference_present"] for r in rows)
    y = sum(r["proof"] for r in rows)
    tp = sum(r["contains_reference"] for r in rows)
    out = {
        "n": len(rows),
        "reference_present": n,
        "proof": y,
        "hits": tp,
        "coverage": y / len(rows),
        "abstention": 1 - y / len(rows),
        "precision": tp / y if y else None,
        "recall": tp / n if n else None,
        "task": "literal reference inside proven span, not entailment",
    }
    store(hub / "reference.json", out)
    print(out)


if __name__ == "__main__":
    score(Path(sys.argv[1]), Path("research/review/core-breakthrough004"))
