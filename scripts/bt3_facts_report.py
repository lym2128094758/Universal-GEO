"""Recompute BT003-04 from the authorized visible development projection only."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from geo.studio.bt3_facts import VERSION, build
from geo.studio.engine_v3_guard import spans


def documents(path):
    docs = json.loads(path.read_bytes())
    if len(docs) != 48 or [d["id"] for d in docs] != [f"F{i:03}" for i in range(1, 49)]:
        raise ValueError("Only the frozen historical development projection is allowed")
    if any(
        set(d) != {"id", "questions", "text", "sector"} or len(d["questions"]) != 2
        for d in docs
    ):
        raise ValueError("Unexpected input fields")
    return docs


def write(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    encoded = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    path.write_text(encoded, encoding="utf8")


def evaluate(source, output):
    docs = documents(source)
    graphs = []
    for doc in docs:
        text = doc["text"]
        graph = build(text, doc["id"], authorized_spans=spans(text))
        assert len({f["fact_id"] for f in graph["facts"]}) == len(graph["facts"])
        for fact in graph["facts"]:
            assert text[slice(*fact["source_span"])] == fact["text"] == fact["evidence"]
        graphs.append(graph)
    facts = [f for g in graphs for f in g["facts"]]
    edges = [e for g in graphs for e in g["edges"]]
    summary = {
        "version": VERSION,
        "families": len(docs),
        "facts": len(facts),
        "families_with_observations": sum(bool(g["facts"]) for g in graphs),
        "families_with_anchors": sum(
            any(f["verification_status"] == "anchored" for f in g["facts"])
            for g in graphs
        ),
        "source_sentences": sum(len(spans(d["text"])) for d in docs),
        "authorized_sentence_spans_with_observations": len(
            {(f["source_id"], f["source_span"]) for f in facts if f["authorization"]}
        ),
        "statuses": Counter(f["verification_status"] for f in facts),
        "relations": Counter(f["predicate"] for f in facts),
        "issues": Counter(issue for f in facts for issue in f["issues"]),
        "modalities": Counter(m for f in facts for m in f["modality"]),
        "edges": Counter(e["kind"] for e in edges),
        "proven_edges": sum(e["proven"] for e in edges),
        "scope": "Historical visible design only. Exact source matches are not human semantic gold.",
    }
    write(output / "relations-local.json", graphs)
    write(output / "facts-summary.json", summary)
    write(
        output / "inputs.json",
        {"sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "version": VERSION},
    )
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("projection", type=Path)
    cli.add_argument("output", type=Path)
    opts = cli.parse_args()
    print(
        json.dumps(evaluate(opts.projection, opts.output), ensure_ascii=False, indent=2)
    )
