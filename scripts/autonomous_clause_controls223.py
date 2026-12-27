"""Diagnostic controls for already generated local fragments. Never alter a receipt."""

import argparse
from collections import Counter
from pathlib import Path

from geo.build_verify.clause_edit import assemble, locate
from geo.build_verify.nli import OfflineNLI
from geo.build_verify.semantic_edit import fresh_prose
from scripts.autonomous_clause223 import decode
from scripts.autonomous_section_replay221 import read
from scripts.geo_research_runner import digest, store

# Deliberate polarity or quantity changes. Bound once to the six frozen inputs.
CONTROLS = (
    ("发展和应用了", "未发展也未应用"),
    ("连接", "无法连接"),
    ("可透過", "不可透過"),
    ("经历了", "未经历"),
    ("分属于", "不属于"),
    ("一個", "三個"),
)


def direction(nli, before, after):
    return [str(nli.infer(before, after).label), str(nli.infer(after, before).label)]


def run(root, nli):
    out = root / "BUILD-223"
    docs = {
        r["family"]: r["research_text"]
        for r in read(root / "BUILD-187/natural-corpus-private-local.json")
    }
    items = read(out / "assignments-private-local.json")
    jobs = read(out / "private-local/ledger.json")["jobs"]
    records = []
    for i, (item, (src, error)) in enumerate(zip(items, CONTROLS, strict=True)):
        job = jobs[f"{i:05}"]
        receipt = job["result"]
        if digest(receipt) != job["result_digest"]:
            raise ValueError("Generation checkpoint mutated")
        doc = docs[item["family"]]
        a, b = item["span"]
        p, q = item["clause"]
        paragraph = doc[a:b]
        old = paragraph[p:q]
        if (
            old != receipt["fragment"]
            or old.count(src) != 1
            or locate(paragraph) != (p, q)
        ):
            raise ValueError("Control is not bound to selected fragment")
        for arm, new in (
            ("observed", decode(receipt["raw"])),
            ("counterfactual", old.replace(src, error)),
        ):
            changed = paragraph[:p] + new + paragraph[q:]
            gate, rebuilt = assemble(paragraph, (p, q), new)
            if rebuilt is not None and changed != rebuilt:
                raise ValueError("Patch replay mismatch")
            # For measurement only, classify even a rejected patch. No clearance path.
            check = fresh_prose(
                doc,
                doc[:a] + changed + doc[b:],
                changed,
                a,
                b,
                queries=[item["question"]],
            )
            records.append(
                {
                    "index": i,
                    "arm": arm,
                    "gate": gate,
                    "wp13": check["wp13"]["status"],
                    "count_guard": "CHINESE_COUNT_OR_CLASSIFIER_CHANGED"
                    in check["guard_findings"],
                    "fragment": direction(nli, old, new),
                    "paragraph": direction(nli, paragraph, changed),
                }
            )
    store(out / "directional-private-local.json", records)

    def summarize(arm):
        rows = [r for r in records if r["arm"] == arm]
        return {
            "n": len(rows),
            "count_guard": sum(r["count_guard"] for r in rows),
            "gate": dict(Counter(r["gate"] for r in rows)),
            "wp13": dict(Counter(r["wp13"] for r in rows)),
            "fragment_mutual": sum(
                r["fragment"] == ["ENTAILMENT", "ENTAILMENT"] for r in rows
            ),
            "paragraph_mutual": sum(
                r["paragraph"] == ["ENTAILMENT", "ENTAILMENT"] for r in rows
            ),
            "paragraph_contradiction": sum(
                "CONTRADICTION" in r["paragraph"] for r in rows
            ),
            "fragment_contradiction": sum(
                "CONTRADICTION" in r["fragment"] for r in rows
            ),
        }

    summary = {arm: summarize(arm) for arm in ("observed", "counterfactual")}
    store(out / "controls.json", summary)
    print(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("nli", type=Path)
    args = parser.parse_args()
    run(args.root, OfflineNLI(args.nli, batch_size=2))
