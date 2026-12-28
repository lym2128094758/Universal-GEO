"""Diagnostic only. Generate probes first, open natural held-out references only after freeze."""

import re
import sys
from collections import Counter
from pathlib import Path

from geo.studio.engine_v3_guard import spans
from geo.studio.engine_v3_lab import locations, measure
from geo.studio.rd3_evidence import pairs
from scripts.bt_infer import peers, search
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.rd3_runner import freeze
from scripts.rd4_matrix421 import grade


def design(d):
    t, qs = d["text"], d["questions"]
    loc = locations(t, qs)
    s, b = [next((t[a:b] for a, b, z in loc if z == q), "") for q in qs]
    other = next(
        (t[i:j] for i, j in spans(t) if t[i:j] not in (s, b) and 8 <= j - i <= 80), ""
    )
    key = " ".join(sorted(pairs(other), key=lambda p: (t.count(p), p))[:4])
    records = {
        "core": (qs[0], s),
        "natural": (qs[1], b),
        "prefix": (other[:10], other),
        "keywords": (key, other),
        "autonomous": ("文中對「" + other[:6] + "」有何說明？", other),
        "paraphrase": ("請說明，" + qs[0].rstrip("?？") + "呢？", s),
        "alternate": ("根據文章，" + qs[0], s),
        "related": ("文中對「" + s[:7] + "」有哪些描述？", s),
        "no_answer": ("虛構編號ZH071的保固期限為何？", ""),
    }
    for name, rx, tail in [
        ("condition", "僅|若|限制|除外|前提", "有哪些限制"),
        ("compare", "較|超過|相對|相比", "如何比較"),
        ("time", r"\d+年|期間|當時", "涉及什麼時間"),
        ("negative", "禁止|未|沒有|不得|不適用", "有哪些否定描述"),
    ]:
        unit = next((t[a:b] for a, b in spans(t) if re.search(rx, t[a:b])), "")
        records[name] = ("「" + unit[:6] + "」" + tail + "？", unit)
    blocks = t.split("\n\n")
    records["cross"] = (
        "首段「" + blocks[0][:5] + "」與末段「" + blocks[-1][:5] + "」分別說明什麼？",
        blocks[-1] if len(blocks) > 1 else "",
    )
    records["multiple"] = (qs[0] + " " + qs[1], b if s and b and s != b else "")
    return {
        k: {
            "query": q if anchor or k == "no_answer" else None,
            "anchor": anchor,
            "origin": "natural" if k in ("core", "natural") else "derived",
        }
        for k, (q, anchor) in records.items()
    }


def run(root, dest):
    docs = read(root / "sealed/design.json")
    probes = {d["id"]: design(d) for d in docs}
    freeze(dest, {"probes-local.json": probes})
    refs = read(root / "sealed/hidden-local.json")
    rows = []
    coverage = Counter()
    for d in docs:
        k = d["id"]
        for tag, r in probes[k].items():
            coverage[tag] += int(bool(r["query"]))
        if len(refs[k]["hidden"]) < 2:
            continue
        ref = refs[k]["hidden"][1]
        versions = read(root / "choices3" / (k + ".json"))["texts"]
        answers = {
            r["arm"]: r
            for r in read(root / "answers3" / (k + ".json"))
            if r["role"] == 1
        }
        active = {tag: r for tag, r in probes[k].items() if r["query"] and r["anchor"]}

        def evaluate(v, active=active):
            return measure(
                v,
                [r["query"] for r in active.values()],
                [r["anchor"] for r in active.values()],
            )

        base = evaluate(d["text"])
        for a in ("A3", "A7", "V3"):
            v = versions[a]
            snap = search(v, peers(d, docs), ref)
            hit = grade(
                [
                    (snap["roles"][j], u)
                    for j, u in snap["parts"].items()
                    if snap["roles"][j].startswith("T")
                ],
                ref,
            )["hit"]
            assert hit == answers[a]["hit"]
            for tag, x, y in zip(active, base, evaluate(v), strict=True):
                rows.append(
                    {
                        "family": k,
                        "arm": a,
                        "probe": tag,
                        "changed": int(v != d["text"]),
                        "pred": int(y["value"] < x["value"]),
                        "dc": int(answers[a]["correct"]) - answers["A0"]["correct"],
                        "da": int(answers[a]["adopted"]) - answers["A0"]["adopted"],
                        "dh": hit - answers["A0"]["hit"],
                    }
                )
    write(dest / "probes.csv", rows)
    write(
        dest / "probe-coverage.csv",
        [{"probe": k, "n": v, "missing": len(docs) - v} for k, v in coverage.items()],
    )
    summary = []
    for a in ("A3", "A7", "V3"):
        for tag in coverage:
            group = [r for r in rows if r["arm"] == a and r["probe"] == tag]
            if not group:
                continue
            for end in ("dc", "da", "dh"):
                tp = sum(r["pred"] and r[end] < 0 for r in group)
                alerts = sum(r["pred"] for r in group)
                actual = sum(r[end] < 0 for r in group)
                summary.append(
                    {
                        "arm": a,
                        "probe": tag,
                        "metric": end,
                        "n": len(group),
                        "tp": tp,
                        "fp": alerts - tp,
                        "fn": actual - tp,
                        "tn": len(group) - alerts - actual + tp,
                        "precision": tp / alerts if alerts else None,
                        "recall": tp / actual if actual else None,
                    }
                )
    write(dest / "probe-summary.csv", summary)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
