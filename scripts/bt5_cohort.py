"""Freeze title-disjoint BT005 evaluation panels without exposing questions to generation."""

import sys
from pathlib import Path

from scripts.bt4_cohort import FORBID, digest, grams, normalize
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze


def build(root):
    old = root.parent / "GEO-CORE-BREAKTHROUGH-004"
    prev = next(old.glob("31_*"))
    p = root.parent / "GEO-REAL-001/raw/cmrc/squad-style-data/cmrc2018_train.json"
    manifest = read(prev / "manifest.json")
    assert (
        file_hash(p) == manifest["file_hash"]
        and file_hash(p.parents[1] / "LICENCE") == manifest["license_hash"]
    )
    seen = {x["title_hash"] for x in manifest["titles"]}
    previous = read(prev / "history.json") + read(prev / "external.json")
    known = [grams(d["text"]) for d in previous]
    qs = {normalize(q) for d in previous for q in d["questions"]}
    by = {}
    for x in read(p)["data"]:
        key = normalize(x["title"])
        if key and digest(key) not in seen:
            by.setdefault(key, []).extend(x["paragraphs"])
    entries = []
    labels = []
    hashes = []
    for key in sorted(by, key=lambda k: digest("BT005-5271|" + k)):
        items = by[key]
        text = "\n\n".join(
            dict.fromkeys(
                item["context"].strip() for item in items if item["context"].strip()
            )
        )
        questions = {
            qa["question"].strip(): qa
            for item in items
            for qa in item["qas"]
            if 4 <= len(qa["question"].strip()) <= 100
        }
        if not 220 <= len(text) <= 1700 or len(questions) < 3 or FORBID.search(text):
            continue
        chosen = list(questions)[:5]
        nq = set(map(normalize, chosen))
        if len(nq) != len(chosen) or nq & qs:
            continue
        g = grams(text)
        if not g or any(len(g & v) >= 0.3 * min(len(g), len(v)) for v in known if v):
            continue
        known.append(g)
        qs.update(nq)
        n = len(entries)
        k = ("T" if n < 60 else "V") + f"{n + 1:03}"
        entries.append({"id": k, "text": text, "questions": chosen[:2]})
        # Separate evaluator-only material; no filtering or selection on answers.
        labels.append(
            {
                "id": k,
                "questions": chosen,
                "answers": [
                    [a["text"] for a in questions[q]["answers"]] for q in chosen
                ],
            }
        )
        hashes.append(
            {
                "id": k,
                "source": digest(text),
                "title": digest(key),
                "visible": digest(str(chosen[:2])),
                "evaluation": digest(str(chosen[2:])),
            }
        )
        if len(entries) == 180:
            break
    assert len(entries) == 180
    out = next(root.glob("22_*"))
    freeze(
        out,
        {
            "cohort.json": {
                "source": manifest["url"],
                "license": manifest["license"],
                "source_hash": file_hash(p),
                "seed": 5271,
                "dedup": "title, normalized questions, 5-gram containment <0.30 vs 300 prior and other accepted titles",
                "scope": "CMRC train, unseen by this round; no claim re pretraining or other prior efforts",
                "articles": hashes,
            },
            "T-input.json": entries[:60],
            "V-input.json": entries[60:],
            "T-evaluator.json": labels[:60],
            "V-evaluator.json": labels[60:],
        },
    )
    freeze(
        out,
        {
            "sealed-hashes.json": {
                p.name: file_hash(p)
                for p in out.glob("*.json")
                if p.name
                in [
                    "T-input.json",
                    "V-input.json",
                    "T-evaluator.json",
                    "V-evaluator.json",
                    "cohort.json",
                ]
            }
        },
    )
    print("frozen", len(entries))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
