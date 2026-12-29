"""FIX-10 replay grid of retrieval probes. Separate development panel from new held-out data."""

import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

from geo.document_processing.knowledge_chunking import TOKENS
from scripts.bt_infer import peers
from scripts.engine_v2_width import write
from scripts.fix001_mechanism import BUDGETS, PANEL
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade
from scripts.rd4_sources431 import overlap
from scripts.v4_environments import Setting, chunks, context, grid, target


def conditions():
    base = grid()
    configs = {
        f"{m}:{b}": replace(base[m], budget=b)
        for m in ("GE-01", "GE-02", "GE-03", "GE-04", "rrf_only", "GE-05", "GE-06")
        for b in BUDGETS
    }
    configs.update(
        {
            m: base[m]
            for m in ("sentence", "stride", "single", "four", "competitor_first")
        }
    )
    configs["reverse"] = Setting(order="reverse")
    return configs


def observe(snap, ref):
    parts = target(snap)
    grade0 = grade(parts, ref)
    ranks = [
        int(i)
        for i, t in snap["parts"].items()
        if snap["roles"][i].startswith("T") and ref["fact"] in t
    ]
    target_size = sum(len(TOKENS.findall(t)) for _, t in parts)
    return {
        "hit": grade0["hit"],
        "complete": grade0["joint"],
        "answer_in_target": grade0["answer"],
        "literal": int(bool(ranks)),
        "first": min(ranks, default=None),
        "used": snap["used"],
        "target_units": target_size,
        "other_units": snap["used"] - target_size,
        "fact_units": len(TOKENS.findall(ref["fact"])) * int(bool(ranks)),
        "parts": len(snap["parts"]),
        "nearby": int(any(ref["fact"] in v and ref["query"] in v for _, v in parts)),
    }


def execute(root, source, out):
    panel = read(source / "design-local.json")
    lock = read(source / "design-lock.json")
    if lock["panel"] != file_hash(source / "design-local.json") or not all(
        file_hash(root / "sealed" / file) == h for file, h in lock["input"].items()
    ):
        raise ValueError("unbound panel")
    docs = read(root / "sealed/design.json")
    if len(docs) != 260 or len(panel) != 12:
        raise ValueError("wrong panel")
    refs = read(root / "sealed/hidden-local.json")
    pins = read(source / "dense-lock.json")
    freeze(
        out,
        {
            "grid-lock.json": {
                "source": file_hash(source / "design-lock.json"),
                "rank": file_hash(source / "dense-lock.json"),
                "code": file_hash(Path(__file__)),
                "engine": file_hash(Path("scripts/v4_environments.py")),
                "grade": file_hash(Path("scripts/rd4_matrix421.py")),
            }
        },
    )
    layouts = []
    all_rows = []
    cfg = conditions()
    for d in docs:
        k = d["id"]
        if k not in panel:
            continue
        if (out / "STOP").exists():
            return
        path = source / "dense" / (k + ".json")
        if file_hash(path) != pins[k] or read(path)["design"] != file_hash(
            source / "design-lock.json"
        ):
            raise ValueError("dense drift")
        dense = read(path)["ranks"]
        record = panel[k]
        s = d["text"][slice(*record["source_range"])]
        versions = record["variants"]
        if record["tokens"]["equal"] != record["tokens"]["fixed"]:
            raise ValueError("unequal controls")
        for arm in PANEL:
            t = versions[arm]
            boxes = chunks(t, Setting())
            areas = [v for v in boxes.values() if s in v]
            surface = sum(len(TOKENS.findall(v)) for v in areas)
            layouts.append(
                {
                    "family": k,
                    "arm": arm,
                    "changed": int(t != d["text"]),
                    "bge_tokens": record["tokens"][arm],
                    "budget_units": record["budget_units"][arm],
                    "paragraphs": len(boxes),
                    "span_count": t.count(s),
                    "repeats_design_query": t.count(d["questions"][0]),
                    "slot_offset": t.index(s) / len(t),
                    "scope_in_block": record["contains_scope"],
                    "density": len(TOKENS.findall(s)) / surface if surface else None,
                    "visible_question_overlap": max(
                        (overlap(d["questions"][0], v) for v in areas), default=None
                    ),
                }
            )
        saved = out / "grid" / (k + ".json")
        if not saved.exists():
            rows = []
            for role, ref in enumerate(refs[k]["hidden"]):
                for arm in PANEL:
                    for mode, settings in cfg.items():
                        blocks = chunks(versions[arm], settings) | peers(
                            d, docs, settings.competitors
                        )
                        snap = context(
                            settings, ref["query"], blocks, dense[str(role)][arm]
                        )
                        if snap["used"] > settings.budget:
                            raise ValueError("budget exceeded")
                        rows.append(
                            {
                                "family": k,
                                "role": role,
                                "arm": arm,
                                "mode": mode,
                                "budget": settings.budget,
                                **observe(snap, ref),
                            }
                        )
            freeze(
                saved.parent,
                {
                    saved.name: {
                        "binding": file_hash(out / "grid-lock.json"),
                        "rows": rows,
                    }
                },
            )
        disk = read(saved)
        if disk["binding"] != file_hash(out / "grid-lock.json"):
            raise ValueError("grid drift")
        keys = Counter(
            (r["family"], r["arm"], r["role"], r["mode"]) for r in disk["rows"]
        )
        if keys != Counter(
            (k, a, i, m)
            for a in PANEL
            for i in range(len(refs[k]["hidden"]))
            for m in cfg
        ):
            raise ValueError("incomplete receipts")
        all_rows.extend(disk["rows"])
        print(k, len(all_rows), flush=True)
    write(source / "fix10-layout.csv", layouts)
    write(out / "fix10-grid.csv", all_rows)
    print("total", len(layouts), len(all_rows))


if __name__ == "__main__":
    execute(*map(Path, sys.argv[1:]))
