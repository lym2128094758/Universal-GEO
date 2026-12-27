"""Four granularities over the same frozen local edits. Shadow measurement only."""

import argparse
import re
from collections import Counter
from pathlib import Path

from geo.build_verify.nli import OfflineNLI
from geo.studio.article import parse_snapshot
from geo.studio.section_scope import resolve_section
from scripts.autonomous_clause223 import decode
from scripts.geo_research_runner import run_items, store
from scripts.rd2_audit225 import read


def scopes(doc, task, replacement):
    a, b = task["span"]
    p, q = task["clause"]
    x, y = a + p, a + q
    section = resolve_section(
        parse_snapshot(doc).blocks, [task["question"]], len(doc)
    ).span
    if not section or not section[0] <= a < b <= section[1]:
        raise ValueError("Section mismatch")
    left = max([a] + [a + m.end() for m in re.finditer(r"[。！？]", doc[a:x])])
    stop = re.search(r"[。！？]", doc[y:b])
    right = y + stop.end() if stop else b
    for label, (lo, hi) in {
        "fragment": (x, y),
        "sentence": (left, right),
        "paragraph": (a, b),
        "section": section,
    }.items():
        yield label, doc[lo:hi], doc[lo:x] + replacement + doc[y:hi]


def main(root, folder, batch=1):
    old = root.parent / "GEO-AUTONOMOUS-RD-001"
    docs = {
        r["family"]: r["research_text"]
        for r in read(old / "BUILD-187/natural-corpus-private-local.json")
    }
    tasks = read(old / "BUILD-223/assignments-private-local.json")
    jobs = read(old / "BUILD-223/private-local/ledger.json")["jobs"]
    items = []
    for i, task in enumerate(tasks):
        doc = docs[task["family"]]
        receipt = jobs[f"{i:05}"]["result"]
        for name, before, after in scopes(doc, task, decode(receipt["raw"])):
            items.append({"i": i, "level": name, "before": before, "after": after})
    model = OfflineNLI(folder, batch_size=batch)
    out = root / "BUILD-263" / f"batch-{batch}"

    def run(item):
        a, b = item["before"], item["after"]
        if len(model.tokenizer.encode(a, b).ids) > model.limit:
            return {"level": item["level"], "verdict": "EXCEEDS_PAIR_LIMIT"}
        labels = [r.label.value for r in model.infer_many([(a, b), (b, a)])]
        return {"level": item["level"], "verdict": "/".join(labels)}

    ledger = run_items(
        items,
        out,
        {"model": model.inference_contract, "contract": "whole-pair-no-truncation-v1"},
        run,
    )
    rows = [
        job["result"] for job in ledger["jobs"].values() if job["status"] == "COMPLETED"
    ]
    if len(rows) != 24:
        raise ValueError("Incomplete paired contexts")
    totals = {
        k: dict(Counter(r["verdict"] for r in rows if r["level"] == k))
        for k in ("fragment", "sentence", "paragraph", "section")
    }
    store(out / "aggregate.json", totals)
    print(totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("nli", type=Path)
    parser.add_argument("--batch", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    main(args.root, args.nli, args.batch)
