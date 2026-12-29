"""Freeze a disjoint set of CMRC training titles for supervised editing research."""

import csv
import sys
from pathlib import Path

from scripts.bt4_cohort import FORBID, digest, grams, normalize
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze


def baseline():
    repo = Path("research/review/core-breakthrough005")

    def rows(name):
        with (repo / name).open(encoding="utf-8-sig") as stream:
            return list(csv.DictReader(stream))

    answers = {
        (r["id"], r["arm"]): r for r in rows("trial-answers.csv") if r["view"] == "raw"
    }
    pairs = [
        (x, answers[k, "NO_OP"])
        for (k, a), x in answers.items()
        if a == "E" and x["changed"] == "1"
    ]
    ok = [
        (x["strict"], y["strict"])
        for x, y in pairs
        if x["observed"] == y["observed"] == "1"
    ]
    audit = {
        "changed": len(pairs),
        "paired": len(ok),
        "wins": sum(a > b for a, b in ok),
        "losses": sum(a < b for a, b in ok),
        "ties": sum(a == b for a, b in ok),
        "joint": sum(x["strict"] == x["safe"] == "1" for x, _ in pairs),
    }
    if tuple(audit.values()) != (91, 87, 7, 11, 69, 0):
        raise ValueError("baseline")
    return audit


def build(root):
    prev = next((root.parent / "GEO-CORE-BREAKTHROUGH-004").glob("31_*"))
    last = next((root.parent / "GEO-CORE-BREAKTHROUGH-005").glob("22_*"))
    source = root.parent / "GEO-REAL-001/raw/cmrc/squad-style-data/cmrc2018_train.json"
    manifest = read(prev / "manifest.json")
    if (
        file_hash(source) != manifest["file_hash"]
        or file_hash(source.parents[1] / "LICENCE") != manifest["license_hash"]
    ):
        raise ValueError("source")
    for name, h in read(last / "sealed-hashes.json").items():
        if file_hash(last / name) != h:
            raise ValueError("history")
    seen = {x["title_hash"] for x in manifest["titles"]} | {
        x["title"] for x in read(last / "cohort.json")["articles"]
    }
    older = read(prev / "history.json") + read(prev / "external.json")
    known = [grams(d["text"]) for d in older]
    seen_q = {normalize(q) for d in older for q in d["questions"]}
    for name in ("T", "V"):
        known.extend(grams(x["text"]) for x in read(last / (name + "-input.json")))
        seen_q.update(
            normalize(q)
            for x in read(last / (name + "-evaluator.json"))
            for q in x["questions"]
        )
    by = {}
    for row in read(source)["data"]:
        key = normalize(row["title"])
        if key and digest(key) not in seen:
            by.setdefault(key, []).extend(row["paragraphs"])
    inputs = []
    labels = []
    ledger = []
    for k in sorted(by, key=lambda k: digest("review-61207|" + k)):
        text = "\n\n".join(
            dict.fromkeys(p["context"].strip() for p in by[k] if p["context"].strip())
        )
        if not 220 <= len(text) <= 1700 or FORBID.search(text):
            continue
        items = {
            q["question"].strip(): q
            for p in by[k]
            for q in p["qas"]
            if 4 <= len(q["question"].strip()) <= 100
        }
        qs = list(items)[:3]
        nq = set(map(normalize, qs))
        if len(nq) != 3 or "" in nq or nq & seen_q:
            continue
        g = grams(text)
        if not g or any(len(g & v) >= 0.30 * min(len(g), len(v)) for v in known if v):
            continue
        seen_q.update(nq)
        known.append(g)
        ident = f"R{len(inputs) + 1:03}"
        inputs.append({"id": ident, "text": text, "questions": qs[:2]})
        labels.append(
            {
                "id": ident,
                "q": qs[2],
                "refs": [a["text"] for a in items[qs[2]]["answers"]],
            }
        )
        ledger.append({"id": ident, "title": digest(k), "article": digest(text)})
        if len(inputs) == 160:
            break
    if len(inputs) != 160:
        raise ValueError("not enough titles")
    panel = next(root.glob("01_*"))
    freeze(
        panel,
        {
            "input.json": inputs,
            "held.json": labels,
            "source.json": {
                "ledger": ledger,
                "source": manifest["url"],
                "license": manifest["license"],
                "source_hash": file_hash(source),
            },
        },
    )
    protocol = {
        "n": len(inputs),
        "seed": 61207,
        "history": len(known) - len(inputs),
        "checks": baseline(),
        "files": {
            n: file_hash(panel / n) for n in ("input.json", "held.json", "source.json")
        },
        "plan": file_hash(Path("docs/roadmap/GEO-REVIEW-001.md")),
    }
    freeze(panel, {"protocol.json": protocol})
    print(protocol["n"], protocol["history"], protocol["checks"])


if __name__ == "__main__":
    build(Path(sys.argv[1]))
