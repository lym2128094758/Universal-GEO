"""Read-only diagnostic, WP13 and independently bound source-span trials."""

import argparse
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.rd3_editor import trial
from scripts.rd2_audit225 import read, scan, store
from scripts.rd3_runner import code_hash, execute, file_hash


def proof(text, report, edit):
    if not edit:
        return {"status": "NOT_RUN"}
    if fingerprint(text) != report["version"] or edit["source"] != report["version"]:
        return {"status": "STALE"}
    p = edit["patch"]
    a, b = p["start"], p["end"]
    if (
        not 0 <= a <= b <= len(text)
        or p["before"] != text[a:b]
        or text[:a] + p["after"] + text[b:] != edit["text"]
    ):
        return {"status": "PATCH_CONFLICT"}
    evidence = {u["id"]: u for u in report["units"]}
    if edit["operation"] != "OP_03B":
        return {"status": "REVIEW_REQUIRED"}
    if len(edit["evidence"]) != 1 or edit["evidence"][0] not in evidence:
        return {"status": "BAD_REFERENCE"}
    u = evidence[edit["evidence"][0]]
    x, y = u["bytes"]
    target = text.encode()[x:y].decode()
    if u["span"] != [a, b] or target != text[a:b] or not target or u["unresolved"]:
        return {"status": "BAD_SPAN"}
    question = report["query"].removeprefix("根据文章，")
    if (
        not question.endswith(("？", "?"))
        or p["after"] != "\n\n问：" + question + "\n答：" + target + "\n\n"
    ):
        return {"status": "DETACHED_ANSWER"}
    if edit["verdict"] != "PASS":
        return {"status": "WP13_NOT_PASSED"}
    return {
        "status": "SOURCE_EXACT",
        "context_complete": None,
        "answer_correct": None,
        "authorized_for_save": False,
    }


def run(r):
    text = r["text"]
    if fingerprint(text) != r["source"]:
        raise ValueError("Unexpected draft")
    q = r["queries"][0]
    baseline = scan(r | {"query": q, "cohort": "new"})
    study = trial(text, q)
    first = study["report"]
    for edit in study["options"]:
        edit["independent"] = proof(text, first, edit)
    groups = {
        "D0": baseline["auto"]["ops"],
        "D1": [o["operation"] for o in first["opportunities"] if o["eligible"]],
        "D2": None,
        "D3": [
            o["operation"]
            for o in first["opportunities"]
            if o["eligible"]
            and all(
                next(u for u in first["units"] if u["id"] == uid)["bindings"]
                for uid in o["evidence"]
            )
        ],
        "D4": [o["operation"] for o in study["options"]],
        "D5": None,
    }
    return {
        "family": r["family"],
        "sector": r["sector"],
        "diagnosis": groups,
        "d0_trace": baseline["auto"],
        **study,
    }


def main(root):
    out = root / "BUILD-327"
    old = root / "BUILD-317/corpus-local.json"
    protocol = root / "protocols/RD3-P1"
    if file_hash(old) != read(protocol / "dataset_manifest.json")["source"]:
        raise ValueError("Input changed")
    docs = read(old)
    sig = {
        "protocol": code_hash(sorted(protocol.glob("*"))),
        "source": code_hash(
            [
                Path("scripts/rd3_diagnose327.py"),
                Path("scripts/rd3_runner.py"),
                *sorted(Path("src/geo/studio").glob("*.py")),
                *sorted(Path("src/geo/build_verify").glob("*.py")),
            ]
        ),
    }
    rows = execute(out / "jobs", docs, sig, run)
    result = {
        "families": len(rows),
        "multiple": sum(len(r["options"]) >= 2 for r in rows),
        "diagnostics": {
            k: sum(bool(r["diagnosis"][k]) for r in rows)
            for k in ("D0", "D1", "D3", "D4")
        },
        "options": dict(
            Counter(
                c["operation"] + "/" + c["verdict"] for r in rows for c in r["options"]
            )
        ),
        "independent": dict(
            Counter(c["independent"]["status"] for r in rows for c in r["options"])
        ),
        "second": dict(Counter(r["second"]["verdict"] for r in rows if r["second"])),
    }
    store(out / "aggregate.json", result)
    print(result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    main(p.parse_args().root)
