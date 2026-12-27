"""Paired paragraph localization. Run once per source tree with the same frozen inputs."""

import argparse
import json
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio import core_rewrite
from geo.studio.intelligence import diagnose
from geo.studio.opportunities import opportunities
from scripts.geo_research_runner import digest, run_items, store


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def select(text, question):
    queries = [question]
    report = diagnose(text, queries, extended=True)
    plan = core_rewrite.semantic_plan(
        text, "markdown", queries, opportunities(report), []
    )
    return plan


def summarize(rows):
    return {
        "families": len({r["family"] for r in rows}),
        "questions": len(rows),
        "selected": sum(r["span"] is not None for r in rows),
        "exact": sum(r["exact"] for r in rows),
        "abstained": sum(r["span"] is None for r in rows),
        "other_span": sum(r["span"] is not None and not r["exact"] for r in rows),
        "scope_status": dict(Counter(r["status"] for r in rows)),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("arm", choices=["baseline", "scoped"])
    args = parser.parse_args()
    root = args.root
    docs = {
        r["family"]: r["research_text"]
        for r in read(root / "BUILD-187/natural-corpus-private-local.json")
    }
    labels = read(root / "BUILD-189/original-only-annotations-private-local.json")
    items = [
        {
            "family": r["family"],
            "query": r["text"],
            "sha": fingerprint(docs[r["family"]]),
        }
        for r in labels
    ]
    out = root / "BUILD-221" / args.arm
    code = Path(core_rewrite.__file__).parent
    if (code / "section_scope.py").exists() != (args.arm == "scoped"):
        raise ValueError("Select the corresponding source tree before running each arm")
    identity = {
        f.name: fingerprint(f.read_text(encoding="utf8")) for f in code.glob("*.py")
    }

    def locate(item):
        plan = select(docs[item["family"]], item["query"])
        picked = plan["picked"]
        return {
            "span": picked["editable_scope"] if picked else None,
            "status": plan.get("section_status", "LEGACY"),
        }

    ledger = run_items(items, out, identity, locate)
    if any(job["status"] != "COMPLETED" for job in ledger["jobs"].values()):
        raise ValueError("Incomplete run. Inspect ledger before retry.")
    # The selector and checkpoint items receive no source annotations.
    rows = []
    for i, label in enumerate(labels):
        choice = ledger["jobs"][f"{i:05}"]["result"]
        rows.append(
            choice
            | {
                "family": label["family"],
                "split": label["split"],
                "exact": choice["span"] == label["answer_scope"],
                "item": digest(items[i]),
            }
        )
    store(out / "scores-private-local.json", rows)
    results = {
        split: summarize([r for r in rows if r["split"] == split])
        for split in sorted({r["split"] for r in rows})
    }
    results["all"] = summarize(rows)
    store(out / "aggregate.json", results)
    print(json.dumps(results))


if __name__ == "__main__":
    main()
