"""Visible projections only. Blind votes, localization, ablations and natural cohorts."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

from geo.studio import bt3_binding, bt3_facts, bt4_semantics
from geo.studio.engine_v3_guard import spans
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash

MODELS = ("qwen3_8b", "qwen25_15b")


def write_csv(p, rows):
    with p.open("w", encoding="utf-8-sig", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def blind(o, hub):
    root = next(o.glob("15_*"))
    with next(
        (o.parent / "GEO-CORE-BREAKTHROUGH-003").glob("28_*/负责人留存映射.csv")
    ).open(encoding="utf-8-sig") as stream:
        mapping = list(csv.DictReader(stream))
    with next(
        (o.parent / "GEO-CORE-BREAKTHROUGH-003").glob("28_*/双版本审阅任务.csv")
    ).open(encoding="utf-8-sig") as stream:
        questions = list(csv.DictReader(stream))
    assert len(mapping) == len(questions) == 38
    lookup = {m["任务"]: m for m in mapping}
    assert len(lookup) == 38 and set(lookup) == {x["任务"] for x in questions}
    mapping = [lookup[x["任务"]] for x in questions]
    summary = {}
    pairs = {}
    rows = []
    for name in MODELS:
        v = root / name
        results = {}
        counts = Counter()
        details = []
        for i, (m, q) in enumerate(zip(mapping, questions, strict=True), 1):
            assert m["任务"] == q["任务"]
            trial = []
            for order in ("甲乙", "乙甲"):
                a = read(v / f"blind-{i}{order}.json")
                counts[a["status"]] += 1
                if "receipt" in a:
                    prompt = a["receipt"]["prompt"]
                    assert json.loads(prompt[prompt.index("[") :]) == [
                        q["问题"],
                        *(q["版本" + c] for c in order),
                    ]
                label = a.get("labels") if a["status"] == "complete" else None
                if label:
                    k = order.index(m["改稿"])
                    trial.append(label[1 - k] + label[k])
                else:
                    trial.append(None)
                details.append(label)
            valid = all(trial)
            consistent = valid and trial[0] == trial[1]
            if consistent:
                results[i] = trial[0]
            rows.append(
                {
                    "model": name,
                    "id": m["族"],
                    "query": int(m["题号"]),
                    "conflict": m["冲突信号"],
                    "proxy_down": float(m["代理变化"]) < 0,
                    "original_new_ab": trial[0],
                    "original_new_ba": trial[1],
                    "paired": valid,
                    "stable": consistent,
                }
            )
        pairs[name] = results
        recs = [read(p) for p in v.glob("answer-*.json")]
        assert len(recs) == 96
        valid = [r for r in recs if r["status"] == "complete"]
        receipts = [
            read(p)["receipt"] for p in v.glob("*.json") if "receipt" in read(p)
        ]
        summary[name] = {
            "blind": counts,
            "swapped": sum(r["paired"] for r in rows if r["model"] == name),
            "stable": len(results),
            "stable_votes": Counter(results.values()),
            "first_yes": sum(t[0] == "Y" for t in details if t),
            "second_yes": sum(t[1] == "Y" for t in details if t),
            "extract": Counter(r["status"] for r in recs),
            "literal": sum(r["literal"] for r in valid),
            "contained": sum(r["contained"] for r in valid),
            "seconds": round(sum(r["elapsed"] for r in receipts), 2),
            "requests": len(receipts),
            "finish": Counter(r["finish"] for r in receipts),
        }
    common = set.intersection(*(set(x) for x in pairs.values()))
    summary["cross"] = {
        "n": len(common),
        "agree": sum(pairs[MODELS[0]][k] == pairs[MODELS[1]][k] for k in common),
    }
    write_csv(root / "blind.csv", rows)
    write_csv(hub / "blind.csv", rows)
    store(hub / "blind.json", summary)
    store(root / "summary.json", summary)
    print(summary)


def covers(spans1, spans2):
    return bool(spans1) and all(
        any(x <= a and b <= y for x, y in spans2) for a, b in spans1
    )


def run(o, hub):
    root = {p.name[:2]: p for p in o.glob("??_*") if p.is_dir()}
    blind(o, hub)
    docs = read(root["31"] / "history.json") + read(root["31"] / "external.json")
    out = root["05"] / "graphs"
    out.mkdir(exist_ok=True)
    rows = []
    ver = file_hash(Path(bt4_semantics.__file__))
    for i, d in enumerate(docs):
        s = d["text"]
        qs = d["questions"]
        key = d["id"]
        z = bt4_semantics.analyze(s, qs, article_id=key)
        assert all(s[a:b] for f in z["facts"] for a, b in [f["source_span"]])
        store(out / (key + ".json"), z)
        old = bt3_binding.analyze(
            s, qs, bt3_facts.build(s, key, authorized_spans=spans(s))
        )
        for j, (b, prev) in enumerate(zip(z["bindings"], old, strict=True)):
            assert qs[j] == b["question"]
            x = b["minimal_evidence"]
            status = b["status"]
            full = status == "FULLY_SUPPORTED"
            r = {
                "id": key,
                "q": j + 1,
                "group": "dev48"
                if i < 48
                else "history152"
                if i < 200
                else "external100",
                "bt3": prev["status"],
                "bt3_match": prev["relation_match"],
                "bt3_located": bool(prev["spans"]),
                "status": status,
                "reason": b["reason"],
                "intent": "|".join(b["intent"]),
                "facts": len(z["facts"]),
                "evidence": len(b["spans"]),
                "minimal": len(x),
                "removals": len(b.get("removal_checks", [])),
                "full": full,
            }
            if not full and x:
                r["minimal"] = 0
            retrieval = (
                read(root["06"] / "retrieval" / (key + ".json"))["rows"][j]
                if i < 48
                else {}
            )
            fusion = []
            for method in ("jieba", "bge"):
                a = retrieval.get(method, [])
                fusion += a
                r[method + "_located"] = bool(a) if i < 48 else None
                r[method + "_verified"] = full and covers(x, a) if i < 48 else None
            for name in MODELS:
                e = read(root["15"] / name / f"answer-{key}-{j}.json") if i < 48 else {}
                r[name] = e.get("status")
                r[name + "_literal"] = e.get("contained")
                if e.get("contained"):
                    quote = e["extraction"]["quote"]
                    a = s.index(quote)
                    fusion.append([a, a + len(quote)])
            r["fused_verified"] = full and covers(x, fusion) if i < 48 else None
            rows.append(r)
    assert len(rows) == 600 and ver == file_hash(Path(bt4_semantics.__file__))
    write_csv(root["30"] / "questions.csv", rows)
    write_csv(hub / "questions.csv", rows)
    summary = {}
    for key, part, folder in (
        ("dev48", rows[:96], "09"),
        ("history152", rows[96:400], "07"),
        ("external100", rows[400:], "10"),
    ):
        write_csv(root[folder] / "questions.csv", part)
        summary[key] = {
            "n": len(part),
            "status": Counter(r["status"] for r in part),
            "old": Counter(r["bt3"] for r in part),
            **{
                k: sum(bool(r[k]) for r in part)
                for k in (
                    "bt3_match",
                    "bt3_located",
                    "full",
                    "jieba_located",
                    "jieba_verified",
                    "bge_located",
                    "bge_verified",
                    "fused_verified",
                )
                if key == "dev48" or not k.startswith(("jieba", "bge", "fused"))
            },
        }
    store(root["06"] / "summary.json", summary | {"code": ver})
    store(hub / "understanding.json", summary)
    print(summary)


if __name__ == "__main__":
    o = Path(sys.argv[1])
    hub = Path("research/review/core-breakthrough004")
    if len(sys.argv) > 2:
        blind(o, hub)
    else:
        run(o, hub)
