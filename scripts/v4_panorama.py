"""Build a private offline viewer and an independently checkable, anonymous summary."""

import csv
import json
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from geo.build_lab.mvp_engine import prompt
from geo.build_strategy import fingerprint
from geo.studio.core002_patch import facts
from geo.studio.engine_v4_review import digest
from geo.studio.engine_v4_review import prompts as blind_prompts
from scripts.bt_infer import peers, search
from scripts.rd4_score471 import score
from scripts.v4_case_review import panel, read
from scripts.v4_trial import designs
from scripts.v4_viewer import PAGE

ARMS = ["NO_OP", "rawPlain", "rawGEO", "rawE06", "V4"]
CATEGORIES = [
    "短答改善",
    "短答退化",
    "普通GEO更优",
    "原稿更优",
    "回答失败",
    "V4改善",
    "V4退化",
    "已证实误阻",
]
MODEL = "qwen25_15b"


def cache(root, key):
    obj = read(root / "cache" / (key + ".json"))
    if obj["key"] != key or fingerprint(obj["prompt"]) != obj["prompt_hash"]:
        raise ValueError("bad local receipt")
    return obj


def diff(a, b):
    source = a.split("\n")
    target = b.split("\n")
    return [
        [op, i, j, x, y]
        for op, i, j, x, y in SequenceMatcher(
            None, source, target, autojunk=False
        ).get_opcodes()
        if op != "equal"
    ]


def material(root, docs, d, choice, refs, out):
    key = d["id"]
    versions = choice["versions"]
    t = d["text"]
    preview = choice["preview"]
    assert versions["NO_OP"] == preview["original"] == t
    assert preview["questions"] == d["questions"]
    assert versions["V4"] == next(
        x["text"] for x in preview["candidates"] if x["id"] == preview["selected_id"]
    )
    answers = read(root / MODEL / (key + ".json"))
    questions = []
    tags = set()
    counts = Counter()
    for i, ref in enumerate(refs[:2]):
        values = {}
        memo = {}
        for arm in ARMS:
            seen = [
                a
                for a in answers
                if a["arm"] == arm and a["role"] == i and a["family"] == key
            ]
            assert len(seen) == 1
            row = seen[0]
            r = cache(root, row["request"])
            v = versions[arm]
            if v not in memo:
                memo[v] = search(v, peers(d, docs), ref)
            snap = memo[v]
            if r["prompt"] != prompt(ref["query"], snap):
                raise ValueError("query or evidence mismatch")
            scored = score(r["raw"], r["finish"], snap, ref)
            for field in (
                "correct",
                "adopted",
                "target",
                "fact",
                "exact",
                "parsed",
                "supported",
            ):
                assert int(scored[field]) == row[field]
            values[arm] = {
                **scored,
                "raw": r["raw"],
                "source_text": snap["parts"].get(scored["source"], ""),
                "role": snap["roles"].get(scored["source"], ""),
                "finish": r["finish"],
                "request": row["request"],
            }
            counts[arm] += int(scored["adopted"])
            counts[arm + "_correct"] += int(scored["correct"])
        a, p, g, e, v = [int(values[x]["adopted"]) for x in ARMS]
        for label, yes in zip(
            CATEGORIES[:7],
            [
                e > a,
                e < a,
                g > a,
                a > g or a > e or a > p,
                any(not x["correct"] for x in values.values()),
                v > a,
                v < a,
            ],
            strict=True,
        ):
            if yes:
                tags.add(label)
        questions.append(
            {
                "question": ref["query"],
                "reference": ref["fact"],
                "aliases": ref["answers"],
                "results": values,
            }
        )
    assert len(questions) == min(2, len(refs)) and questions
    review = {}
    for arm in ("rawGEO", "rawE06"):
        f = out / "private-ratings" / (key + "-" + arm + ".json")
        if not f.exists():
            continue
        raw = read(f)
        record = raw["review"]
        assert record["binding"] == digest([t, versions[arm], d["questions"]])
        assert (
            not record["approval"]
            and not record["authorized_for_save"]
            and record["machine_only"]
        )
        assert raw["device"] == "CPU" and [x["role"] for x in raw["receipts"]] == [
            "A",
            "C",
        ]
        expected = blind_prompts(t, versions[arm], d["questions"], raw["flip"])
        assert len(record["dimensions"]) == 18
        for response in raw["receipts"]:
            role = response["role"]
            assert response["prompt"] == expected[role][0]
            assert response["usage"]["completion_tokens"] > 0
            assert json.loads(response["raw"]) == response["answer"]
            assert record["roles"][role]["pick"] == response["answer"]["pick"]
        assert all(x["status"] != "NOT_RUN" for x in record["roles"].values())
        review[arm] = record
    ordinary = read(root / "ordinary" / (key + ".json"))
    prompts = {}
    for arm, code in (("rawPlain", "A1"), ("rawGEO", "A2")):
        assert ordinary[code]["text"] == versions[arm]
        if ordinary[code]["state"] == "NO_SLOT":
            assert ordinary[code]["text"] == t
            prompts[arm] = "NO_SLOT · 无授权原句，未发起模型编辑。"
        else:
            prompts[arm] = cache(root, ordinary[code]["request"])["prompt"]
    candidates = preview["candidates"]
    options = {k: versions[k] for k in ARMS}
    options.update({"op/" + x["id"]: x["text"] for x in candidates})
    info = {x["id"]: {k: v for k, v in x.items() if k != "text"} for x in candidates}
    assert len(info) == len(candidates)
    assert all(q["reference"] in t for q in questions)
    stats = {
        "case": key,
        "sector": d["sector"],
        "selected": preview["selected_id"],
        "candidate_count": len(candidates),
        "reviewed": len(review),
        "plain_state": ordinary["A1"]["state"],
        "geo_state": ordinary["A2"]["state"],
        "hidden_count": len(questions),
    }
    for name in ARMS:
        stats[name + "_strict"] = counts[name]
        stats[name + "_correct"] = counts[name + "_correct"]
        stats[name + "_changed"] = int(versions[name] != t)
    for name in ("rawGEO", "rawE06"):
        stats[name + "_review"] = (
            review[name]["status"] if name in review else "NOT_RUN"
        )
    for tag in CATEGORIES:
        stats[tag] = int(tag in tags)
    return {
        "id": key,
        "sector": d["sector"],
        "dataset": d["group"],
        "tags": sorted(tags),
        "original": t,
        "facts": facts(t),
        "questions": questions,
        "diagnosis": preview["diagnosis"],
        "visible": d["questions"],
        "strategy": preview["selected_id"],
        "reason": preview["reason"],
        "rules": choice["decisions"],
        "options": options,
        "candidate": info,
        "audit": choice["audits"],
        "states": choice["ordinary"],
        "instructions": prompts,
        "reviews": review,
        "diff": {a: diff(t, v) for a, v in options.items()},
        "stats": stats,
    }


def run(root, out, public, *, preview=False):
    docs = designs(root)
    labels = read(root / "sealed/hidden-local.json")
    lookup = {x["id"]: x for x in docs}
    rows = []
    for key, choice in panel(root):
        row = material(root, docs, lookup[key], choice, labels[key]["hidden"], out)
        if not preview and len(row["reviews"]) != 2:
            raise RuntimeError("missing CPU receipts")
        rows.append(row)
    assert len(rows) == 36
    stats = [r["stats"] for r in rows]
    path = out / ("preview" if preview else "private-cases")
    path.mkdir(exist_ok=True, parents=True)
    for r in rows:
        (path / (r["id"] + ".json")).write_text(
            json.dumps(r, ensure_ascii=False, indent=2), encoding="utf8"
        )
    summary = {
        "cases": len(rows),
        "hidden_questions": sum(len(x["questions"]) for x in rows),
        "model": MODEL,
        "sampling": "First 36 sealed IDs, descriptive only",
        "reviews": sum(r["reviewed"] for r in stats),
        "candidates": sum(r["candidate_count"] for r in stats),
        "unique_answer_receipts": len(
            {
                item["request"]
                for r in rows
                for q in r["questions"]
                for item in q["results"].values()
            }
        ),
        "review_requests": sum(r["reviewed"] for r in stats) * 2,
        "no_slot": sum(r["geo_state"] == "NO_SLOT" for r in stats),
        "selected": dict(Counter(r["selected"] for r in stats)),
        "sectors": dict(Counter(r["sector"] for r in stats)),
        "result": {
            k: {
                field: sum(r[k + "_" + field] for r in stats)
                for field in ("strict", "correct", "changed")
            }
            for k in ARMS
        },
        "tags": {k: sum(r[k] for r in stats) for k in CATEGORIES},
        "verdicts": {
            k: dict(Counter(r[k + "_review"] for r in stats))
            for k in ("rawGEO", "rawE06")
        },
        "human": 0,
        "confirmed_false_blocks": "No human gold labels",
    }
    js = (
        json.dumps(
            {"rows": rows, "stats": summary}, ensure_ascii=False, separators=(",", ":")
        )
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    html = PAGE.replace("%%PAYLOAD%%", js)
    (path / "index.html").write_text(html, encoding="utf8")
    if not preview:
        public.mkdir(parents=True, exist_ok=True)
        (public / "v4-cases.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
        with (public / "v4-cases.csv").open("w", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(stats[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(stats)
    print(summary)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), preview="--preview" in sys.argv[4:])
