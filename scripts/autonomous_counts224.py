"""Count surface risks on frozen prose, one intervention per family, and historical edits."""

import argparse
from collections import Counter
from itertools import permutations
from pathlib import Path

from geo.build_verify.han_counts import compare, mentions
from geo.build_verify.semantic_edit import fresh_prose
from geo.studio.article import parse_snapshot
from scripts.autonomous_section_replay221 import read
from scripts.geo_research_runner import store


def pairs(root):
    legacy = read(root / "BUILD-159/first-failure-private-local.json")
    for arm, rows in legacy.items():
        for r in rows:
            yield "159-" + arm, r.get("original", r.get("source")), r["candidate"]
    for study, path in (
        ("176", "BUILD-176/semantic-private-local.json"),
        ("180", "BUILD-180/anchored-rewrite-private-local.json"),
        ("222", "BUILD-222/private-local/ledger.json"),
    ):
        records = read(root / path)
        for record in records.get("jobs", records).values():
            r = record.get("new", record.get("result", record))
            yield study, r["original"], r.get("candidate")
    for record in read(root / "BUILD-223/private-local/ledger.json")["jobs"].values():
        from scripts.autonomous_clause223 import decode

        r = record["result"]
        yield "223-fragments", r["fragment"], decode(r["raw"])


def binding_controls():
    # Keep both the statement ordering and number ordering free to vary.
    totals = Counter(spurious=0)
    for relation in ("有", "配有", "："):
        for size in (2, 3, 4):
            names = "甲乙丙丁"[:size]
            counts = "一二三四"[:size]

            def render(subjects, values, relation=relation):
                return "，".join(
                    name + "仓" + relation + value + "件"
                    for name, value in zip(subjects, values, strict=True)
                )

            source = render(names, counts)
            for labels in permutations(names):
                for numbers in permutations(counts):
                    changed = dict(zip(labels, numbers, strict=True)) != dict(
                        zip(names, counts, strict=True)
                    )
                    flags = compare(source, render(labels, numbers))
                    totals["altered" if changed else "intact"] += 1
                    if flags["explicit_binding_change"]:
                        totals["detected" if changed else "spurious"] += 1
                    if not changed and flags["count_change"]:
                        totals["intact_but_order_changed"] += 1
                    if changed and not flags["count_change"]:
                        totals["altered_with_same_order"] += 1
    return dict(totals)


def summarize(root):
    history = {}
    for arm, source, edited in pairs(root):
        if not edited or source == edited:
            continue
        entry = history.setdefault(arm, Counter())
        entry["changed"] += 1
        entry.update(compare(source, edited))
    docs = read(root / "BUILD-187/natural-corpus-private-local.json")
    terms = Counter()
    audit = Counter()
    cases = []
    for doc in docs:
        text = doc["research_text"]
        hits = list(mentions(text))
        terms.update(w for _, _, _, w in hits if w)
        audit["families"] += 1
        audit["with_match"] += bool(hits)
        audit["literal_matches"] += len(hits)
        audit["with_ambiguous_match"] += any(w for _, _, _, w in hits)
        # Use one bounded paragraph per family. Perturb only a single written numeral.
        for block in parse_snapshot(text, "markdown").blocks:
            if block.block_type != "PARAGRAPH":
                continue
            a, b = block.source_start, block.source_end
            if not 25 <= b - a <= 340:
                continue
            paragraph = text[a:b]
            hit = next(
                (
                    (p, q, value)
                    for p, q, value, w in mentions(paragraph)
                    if not w
                    and value[0] in "一二三四五六七八九两兩"
                    and value[1] in "个個座條条台臺套件名箱張张辆輛"
                ),
                None,
            )
            if hit is None:
                continue
            p, _, value = hit
            replacement = "三" if value[0] != "三" else "二"
            changed = paragraph[:p] + replacement + paragraph[p + 1 :]
            check = fresh_prose(text, text[:a] + changed + text[b:], changed, a, b)
            codes = check["guard_findings"]
            cases.append(
                {
                    "family": doc["family"],
                    "offset": a + p,
                    "literal": value,
                    "wp13": check["wp13"]["status"],
                    "count_guard": "CHINESE_COUNT_OR_CLASSIFIER_CHANGED" in codes,
                    "status": check["status"],
                }
            )
            break
    aggregate = {
        "synthetic_bindings": binding_controls(),
        "history": history,
        "prose": audit,
        "ambiguous": dict(terms),
        "interventions": {
            "families": len(cases),
            "wp13": dict(Counter(r["wp13"] for r in cases)),
            "count_guard": sum(r["count_guard"] for r in cases),
            "blocked": sum(r["status"] == "BLOCKED" for r in cases),
        },
    }
    out = root / "BUILD-224"
    out.mkdir(exist_ok=True)
    store(out / "interventions-private-local.json", cases)
    store(out / "aggregate.json", aggregate)
    print(aggregate)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    summarize(parser.parse_args().root)
