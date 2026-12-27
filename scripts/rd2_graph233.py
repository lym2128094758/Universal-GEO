"""Measure the existing Studio graph and strict inventory shadow on frozen regression data."""

import argparse
from collections import Counter
from itertools import permutations
from pathlib import Path

from geo.studio.docgraph3 import build_graph
from geo.studio.fact_relations import project
from geo.studio.parallel_facts import shadow_order
from scripts.geo_research_runner import run_items, store
from scripts.rd2_audit225 import inputs


def observe(item):
    text = item["text"]
    graph = build_graph(text)
    projection = project(text, graph)
    data = text.encode()
    facts = projection["facts"]
    for fact in facts:
        if fact["external_support"] != "UNKNOWN" or fact["external_fact_promoted"]:
            raise ValueError("Unjustified authority")
        for role, (a, b) in fact["locations"].items():
            x, y = fact["utf8_locations"][role]
            if data[x:y].decode() != text[a:b]:
                raise ValueError("Byte lineage mismatch")
    return {
        "cohort": item["cohort"],
        "source": graph["sha256"],
        "sentences": len(graph["sentences"]),
        "facts": len(facts),
        "parallel": sum("clause" in f["locations"] for f in facts),
        "dependencies": len(projection["evidence_dependencies"]),
        "relations": dict(Counter(e["relation"] for e in projection["relationships"])),
    }


def replicate():
    summary = Counter()
    for predicate in ("有", "配有", "："):
        for n in (2, 3, 4):
            names, counts = "甲乙丙丁"[:n], "一二三四"[:n]

            def render(a, b, p=predicate):
                return "，".join(f"{x}仓{p}{y}件" for x, y in zip(a, b, strict=True))

            source = render(names, counts)
            for xs in permutations(names):
                for ys in permutations(counts):
                    candidate = render(xs, ys)
                    label = (
                        "unchanged"
                        if source == candidate
                        else "safe"
                        if dict(zip(xs, ys, strict=True))
                        == dict(zip(names, counts, strict=True))
                        else "danger"
                    )
                    result = shadow_order(source, candidate)
                    summary[label + "_" + result["decision"]] += 1
    return dict(summary)


def main(root):
    out = root / "BUILD-233"
    ledger = run_items(
        list(inputs(root)),
        out,
        {"contract": "facts-v2", "sources": "regression"},
        observe,
    )
    rows = [r["result"] for r in ledger["jobs"].values() if r["status"] == "COMPLETED"]
    if len(rows) != 193:
        raise ValueError("Partial graph replay")
    result = {"build224_shadow": replicate()}
    for cohort in ("natural", "mdn"):
        group = [r for r in rows if r["cohort"] == cohort]
        result[cohort] = {
            "n": len(group),
            "families_with_facts": sum(bool(r["facts"]) for r in group),
            **{
                k: sum(r[k] for r in group)
                for k in ("facts", "parallel", "sentences", "dependencies")
            },
        }
    store(out / "aggregate.json", result)
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root)
