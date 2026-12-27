"""Rebuild previous arm counts and isolate new title families before retrieval."""

import argparse
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from geo.build_lab.mvp_engine import profile, proxy, retrieve
from scripts.rd2_audit225 import fingerprint, read, store
from scripts.rd3_runner import file_hash, freeze
from scripts.rd3_sources317 import grams
from scripts.rd4_matrix421 import split
from scripts.rd4_sources431 import FORBID, norm, official

SECTORS = {
    "交通运输": "铁路|鐵路|車站|车站|高速公路|航线|航空|機場|机场|客運|地鐵|地铁|港口|公交|鐵道",
    "体育赛事": "球員|球员|球隊|足球|联赛|聯賽|冠軍|运动员|運動員|籃球|賽季|赛季",
    "文化传媒": "電視|电视|電臺|广播|電影|电影|演员|演員|歌手|小说|小說|漫画|作家|专辑|專輯|遊戲|游戏|動畫|動畫片",
    "文博旅游": "景区|景區|教堂|博物館|博物馆|旅游|旅遊|文物|寺廟|寺院|古蹟|古迹|公园|公園|旅遊景點|纪念馆|教會|文化遗产|國家公園",
    "教育科研": "大學|大学|學院|学院|学校|學校|教授|学者|學者|研究所|研究院|科学家|科學家|中學|中学",
    "产业经济": "公司|工业|工業|企业|企業|银行|銀行|产业|產業|商业|商業|制造|製造|農業|农业|工厂|工廠|股份|集团|集團|贸易|貿易",
}


def prepare(root, prior):
    history = []
    for f in (
        prior / "BUILD-431/articles-local.json",
        prior.parent / "GEO-AUTONOMOUS-RD-003/BUILD-317/corpus-local.json",
        prior.parent / "GEO-AUTONOMOUS-RD-003/BUILD-401/source-local.json",
        prior.parent
        / "GEO-AUTONOMOUS-RD-001/BUILD-187/natural-corpus-private-local.json",
        prior.parent
        / "GEO-CORE-OPTIMIZATION-001/BUILD-152/natural-runs-private-local.json",
        next((prior.parent / "GEO-REAL-001/BUILD-118").glob("CMRC*.json")),
    ):
        history.extend(read(f))
    seen = set()
    hashes = set()
    idx = defaultdict(list)
    sizes = []
    templates = set()

    def register(title, t):
        seen.add(norm(title))
        hashes.add(fingerprint(t))
        templates.add(re.sub(r"\d+", "N", norm(t.replace(title, ""))))
        gg = grams(t)
        for z in gg:
            idx[z].append(len(sizes))
        sizes.append(len(gg))

    for x in history:
        register(
            x.get("title") or x.get("name") or "",
            x.get("text") or x.get("research_text") or x["source"],
        )
    import json

    legacy = prior.parent / "GEO-REAL-001/dataset117/documents.jsonl"
    with legacy.open(encoding="utf-8-sig") as stream:
        older = [json.loads(line) for line in stream]
    for x in older:
        if x["dataset"] in ("cmrc", "miracl"):
            register(x["title"], x["text"])
    n = len(history) + len(older)
    pool = []
    drops = Counter()
    for item in read(prior / "sources/downloaded.json"):
        g = item["group"]
        if g != "DRCD" or "error" in item:
            continue
        f = prior / "sources" / g / "pages" / item["path"]
        if file_hash(f) != item["sha256"]:
            raise ValueError("source drift")
        for title, t, qs in official(read(f), g):
            if (
                len(qs) < 3
                or len(t) < 190
                or FORBID.search(t)
                or any(FORBID.search(q["query"]) for q in qs)
            ):
                drops["filter"] += 1
                continue
            weights = {
                k: len(re.findall(v, title * 4 + t[:380])) for k, v in SECTORS.items()
            }
            sector = max(weights, key=weights.get)
            if not weights[sector]:
                drops["unclassified"] += 1
                continue
            pool.append((sector, title, t, qs, g, weights[sector]))
    random.Random(62002).shuffle(pool)
    buckets = defaultdict(list)
    for sector, title, t, qs, g, w in sorted(pool, key=lambda r: -r[-1]):
        if (
            norm(title) in seen
            or fingerprint(t) in hashes
            or re.sub(r"\d+", "N", norm(t.replace(title, ""))) in templates
        ):
            drops["identity"] += 1
            continue
        gg = grams(t)
        if not gg or any(
            count >= min(len(gg), sizes[i]) * 0.3
            for i, count in Counter(i for z in gg for i in idx.get(z, ())).items()
        ):
            drops["near"] += 1
            continue
        register(title, t)
        buckets[sector].append((title, t, qs, g))
    design = []
    refs = {}
    lookup = {}
    for j, (sector, docs) in enumerate(sorted(buckets.items())):
        for i, (title, t, qs, g) in enumerate(docs):
            k = f"N{j + 1}{i + 1:02d}"
            design.append(
                {
                    "id": k,
                    "sector": sector,
                    "group": g,
                    "text": t,
                    "questions": [u["query"] for u in qs[:2]],
                    "panel": i < 4,
                    "vector": i == 0,
                }
            )
            refs[k] = {
                "validation": qs[2:3] if len(qs) > 3 else [],
                "hidden": qs[3:5] if len(qs) > 3 else qs[2:3],
                "design": qs[:2],
            }
            lookup[k] = {
                "title": title,
                "sha256": fingerprint(t),
                "ids": [u["id"] for u in qs],
            }
    freeze(
        root / "data",
        {
            "design.json": design,
            "labels-local.json": refs,
            "sources-local.json": lookup,
        },
    )
    stats = {
        "history": n,
        "eligible": {k: len(v) for k, v in buckets.items()},
        "exclusions": drops,
        "n": len(design),
        "hidden": sum(len(x["hidden"]) for x in refs.values()),
    }
    store(root / "data/summary.json", stats)
    print(stats)


def replay(root, base):
    sums = Counter()
    reasons = Counter()
    operations = Counter()
    status = Counter()
    seen = Counter()
    details = []
    for i, x in enumerate(read(base / "inputs/batch.json")):
        a = read(base / f"safe/batch/qwen25_15b/{i:05}.json")["result"]
        if a["retained"] != x["text"]:
            raise ValueError("input mismatch")
        status[a["status"]] += 1
        if a.get("plan"):
            operations[a["plan"]["operation"]] += 1
        vals = a["drafts"]
        sums["families"] += 1
        sums["plans"] += bool(a.get("plan"))
        sums["edited_families"] += any("text" in z for z in vals.values())
        sums["review_families"] += any(
            z["status"] == "REVIEW_REQUIRED" for z in vals.values()
        )

        def score(t, qs=x["queries"][:2]):
            return [proxy(q, retrieve(profile("GE-02"), q, split(t))) for q in qs]

        anchor = score(x["text"])
        ok = []
        for name, z in vals.items():
            s = z["status"]
            u = z.get("review", {})
            nli = u.get("independent_nli") or {}
            seen[s] += 1
            sums["slots"] += 1
            sums["text"] += "text" in z
            sums["wp13_pass"] += z.get("wp13") == "PASS"
            sums["nli_both"] += (
                nli.get("source_to_candidate")
                == nli.get("candidate_to_source")
                == "ENTAILMENT"
            )
            sums["authorized"] += bool(z.get("authorized_for_save"))
            if name not in ("planned", "evidence", "repair"):
                reason = "excluded"
            elif "text" not in z:
                reason = "no_text"
            elif s != "REVIEW_REQUIRED":
                reason = "ineligible"
            else:
                diff = [a - b for a, b in zip(score(z["text"]), anchor, strict=True)]
                reason = "negative" if min(diff) < 0 else "eligible"
                if reason == "eligible":
                    ok.append((sum(diff), -len(z["patch"]["after"]), name))
            reasons[reason] += 1
        choice = max(ok)[2] if ok else "FALLBACK"
        details.append([f"F{i + 1:03}", a["status"], len(vals), len(ok), choice])
        sums["selected"] += bool(ok)
        sums["fallback"] += not ok
    rr = read(base / "engine/full/scored-local.json")
    scores = {}
    for arm in sorted({x["arm"] for x in rr}):
        rows = [
            x
            for x in rr
            if x["engine_id"] == "GE-02"
            and x["endpoint"] == "official"
            and x["arm"] == arm
        ]
        scores[arm] = {
            k: sum(bool(y[k]) for y in rows)
            for k in (
                "correct",
                "adopted",
                "hit",
                "exact",
                "supported",
                "fact",
                "changed",
            )
        } | {"n": len(rows), "blocked": sum(y["status"] == "BLOCKED" for y in rows)}
    out = {
        "sums": sums,
        "plan": status,
        "drafts": seen,
        "pool": reasons,
        "ops": operations,
        "scores": scores,
    }
    print(out)
    store(root / "baseline.json", out | {"details": details})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("root", "mvp", "prior"):
        ap.add_argument(k, type=Path)
    a = ap.parse_args()
    replay(a.root, a.mvp)
    prepare(a.root, a.prior)
