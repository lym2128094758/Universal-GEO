"""Article-paired, whitespace-normalized reference visibility. No answer or platform claims."""

import argparse
import csv
import random
import re
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.experiments.local_pilot_retrieval import rank
from geo.studio.candidate_review import review
from scripts.evaluate_real119 import shown
from scripts.geo_research_runner import run_items, store
from scripts.rd2_audit225 import inputs, read
from scripts.run_competition139 import chunks

BUDGETS = (120, 256, 512, 1024, 2048)
SPLITS = ("fixed", "paragraph", "section")


def pieces(text, method):
    if method == "fixed":
        return [text[i : i + 450] for i in range(0, len(text), 450)]
    if method == "paragraph":
        return list(chunks(text, maximum=450))
    if method == "section":
        return [
            s[i : i + 450]
            for s in re.split(r"(?m)(?=^#{1,6}\s)", text)
            for i in range(0, len(s), 450)
        ]
    raise ValueError("Unknown segment method")


def outcome(text, query, reference):
    result = {}
    needle = re.sub(r"\s+", "", reference)
    if not needle:
        raise ValueError("Missing reference")
    for split in SPLITS:
        collection = {
            f"T{i:05}": body
            for i, body in enumerate(pieces(text, split))
            if body.strip()
        }
        ranking = rank(query, collection, None)["bm25"]
        order = [r["key"] for r in ranking]
        for budget in BUDGETS:
            packed, used = shown(collection, order, budget)
            result[f"{split}/{budget}"] = {
                "visible": int(
                    any(needle in re.sub(r"\s+", "", body) for _, body in packed)
                ),
                "used": used,
            }
    return result


def paired_interval(values):
    if not values:
        return [None, None]
    rng = random.Random(271)
    reps = sorted(
        sum(rng.choices(values, k=len(values))) / len(values) for _ in range(2000)
    )
    return [round(reps[i], 6) for i in (49, 1949)]


def execute(root):
    prev = root.parent / "GEO-AUTONOMOUS-RD-001"
    labels = {
        (r["family"], r["text"]): r["answer_scope"]
        for r in read(prev / "BUILD-189/original-only-annotations-private-local.json")
    }
    cases = [r for r in inputs(root) if r["cohort"] == "natural"]
    formal = {
        r["result"]["source"]: r["result"]["run"]
        for r in read(root / "BUILD-225/db/ledger.json")["jobs"].values()
    }
    out = root / "BUILD-271"

    def run(row):
        text = row["text"]
        query = row["query"]
        base = formal[fingerprint(text)]
        trials = base["rounds"] + base["rejected"] if base else []
        arms = {
            "A0": text,
            "A3": base["rounds"][0]["text"] if base and base["rounds"] else text,
        }
        inspection = review(arms["A3"], "markdown", [query], [])
        split = next(
            (
                c
                for c in inspection["candidates"]
                if c["action"] == "RESEARCH_LAYOUT_SPLIT" and c["verdict"] == "PASS"
            ),
            None,
        )
        arms["A6"] = split["text"] if split else arms["A3"]
        # Keep only a checkpoint that beat the original in the formal workflow.
        arms["A7"] = base["text"] if base else text
        a, b = labels[row["family"], query]
        cache = {}
        observations = {}
        for arm, article in arms.items():
            if article not in cache:
                cache[article] = outcome(article, query, text[a:b])
            observations[arm] = cache[article]
        return {
            "family": row["family"],
            "sector": row["sector"],
            "question": query,
            "reference": [a, b],
            "versions": arms,
            "trials": [
                {
                    "operation": r["operation"],
                    "verdict": r["verdict"],
                    "text": r["text"],
                }
                for r in trials
            ],
            "inspection": inspection,
            "observations": observations,
        }

    ledger = run_items(
        cases,
        out,
        {
            "protocol": read(root / "protocol.json"),
            "endpoint": "single-retrieved-passage",
            "version": 1,
        },
        run,
    )
    rows = [r["result"] for r in ledger["jobs"].values() if r["status"] == "COMPLETED"]
    if len(rows) != 123:
        raise ValueError("Incomplete cases")
    summary = {
        "n": len(rows),
        "sectors": dict(Counter(r["sector"] for r in rows)),
        "changed": {
            arm: sum(r["versions"][arm] != r["versions"]["A0"] for r in rows)
            for arm in ("A3", "A6", "A7")
        },
        "second_step_changes": sum(
            r["versions"]["A6"] != r["versions"]["A3"] for r in rows
        ),
        "comparisons": {},
    }
    output = []
    for cell in rows[0]["observations"]["A0"]:
        method, budget = cell.split("/")
        for arm in ("A0", "A3", "A6", "A7"):
            diffs = []
            edited = []
            for i, r in enumerate(rows):
                o = r["observations"]
                delta = o[arm][cell]["visible"] - o["A0"][cell]["visible"]
                changed = r["versions"][arm] != r["versions"]["A0"]
                diffs.append(delta)
                if changed:
                    edited.append(delta)
                output.append(
                    [
                        i + 1,
                        r["sector"],
                        method,
                        int(budget),
                        arm,
                        int(changed),
                        o[arm][cell]["used"],
                        o[arm][cell]["visible"],
                        delta,
                    ]
                )
            summary["comparisons"][arm + "/" + cell] = {
                "n": len(diffs),
                "wins": diffs.count(1),
                "losses": diffs.count(-1),
                "absolute_hits": sum(
                    r["observations"][arm][cell]["visible"] for r in rows
                ),
                "paired_ci": paired_interval(diffs),
                "edited_n": len(edited),
                "edited_ci": paired_interval(edited),
            }
    store(out / "aggregate.json", summary)
    with (root / "10_多切分与Token预算实验.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        w = csv.writer(stream)
        w.writerow(
            [
                "文章族序号",
                "行业",
                "切分",
                "Token预算",
                "实验臂",
                "相对原文有改动",
                "实际Token",
                "单块参考段完整可见",
                "相对原文变化",
            ]
        )
        w.writerows(output)
    print(summary["changed"], summary["second_step_changes"], len(output))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    execute(p.parse_args().root)
