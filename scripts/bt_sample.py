"""Rebuild the split in an isolated destination using prior local exclusion sets."""

import datetime
import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from scripts.rd3_runner import freeze
from scripts.rd3_sources317 import grams
from scripts.rd4_sources431 import FORBID, norm, official


def prepare(
    base, target, *, extra=(), per_topic=34, seed=18501, prefix="B", total=None
):
    d = base / "GEO-MVP-001"
    old = d.parent / "GEO-AUTONOMOUS-RD-004"

    def read(p):
        return json.loads(p.read_text(encoding="utf8"))

    def save(p, v):
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(v, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
        tmp.replace(p)

    def sha(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    def now():
        return datetime.datetime.now().astimezone().isoformat()

    m = d
    d = m.parent / "GEO-CORE-002"
    p = d / "lab"
    prev = d.parent / "GEO-AUTONOMOUS-RD-003"
    e = d.parent / "GEO-ENGINE-V1"
    dest = target / "sealed"
    if (
        not (target / "preregistration.json").is_file()
        or (target / "pretrain-isolation.json").exists()
    ):
        raise ValueError("require new registered output")
    history = []
    for f in (
        old / "BUILD-431/articles-local.json",
        prev / "BUILD-317/corpus-local.json",
        prev / "BUILD-401/source-local.json",
        old.parent
        / "GEO-AUTONOMOUS-RD-001/BUILD-187/natural-corpus-private-local.json",
        old.parent
        / "GEO-CORE-OPTIMIZATION-001/BUILD-152/natural-runs-private-local.json",
        next((old.parent / "GEO-REAL-001/BUILD-118").glob("CMRC*.json")),
        m / "inputs/batch.json",
    ):
        history.extend(read(f))
    for root in [d / "data", *p.glob("*pilot*")]:
        names = read(root / "sources-local.json")
        for x in read(root / "design.json"):
            history.append({"title": names[x["id"]]["title"], "text": x["text"]})
    titles = set()
    templates = set()
    counts = []
    index = defaultdict(list)

    def put(title, t):
        titles.add(norm(title))
        templates.add(re.sub(r"\d+", "N", norm(t.replace(title, ""))))
        gg = grams(t)
        for g in gg:
            index[g].append(len(counts))
        counts.append(len(gg))

    for z in history:
        put(
            z.get("title") or z.get("name") or "",
            z.get("text") or z.get("research_text") or z["source"],
        )
    with (old.parent / "GEO-REAL-001/dataset117/documents.jsonl").open(
        encoding="utf-8-sig"
    ) as stream:
        for line in stream:
            x = json.loads(line)
            if x["dataset"] in ("cmrc", "miracl"):
                put(x["title"], x["text"])

    prior = next(e.glob("03*/sealed"))
    keys0 = read(prior / "keys-local.json")
    for z in read(prior / "design.json"):
        put(keys0[z["id"]]["title"], z["text"])
    for title, t, _ in official(read(old / "sources/DRCD/pages/DRCD_dev.json"), "DRCD"):
        put(title, t)
    used = set()
    for path in [
        prior,
        next(base.glob("GEO-ENGINE-V2/10_*/sealed")),
        next(base.glob("GEO-ENGINE-V3/18_*/sealed")),
        *extra,
    ]:
        h = read(path / "hidden-local.json")
        key = read(path / "keys-local.json")
        for row in read(path / "design.json"):
            i = row["id"]
            put(key[i]["title"], row["text"])
            used.update(
                norm(q["query"]) for role in ("design", "hidden") for q in h[i][role]
            )
    used.update(norm(q) for z in read(m / "inputs/batch.json") for q in z["queries"])
    source = next(base.glob("GEO-ENGINE-V2/10_*/DRCD_training.json"))
    assert (
        sha(source)
        == "5e6268091ab98f0bb858f03c77fba85e23b31e49a91638e4f22d0d8ec703f79a"  # pragma: allowlist secret - public DRCD file checksum
    )
    seq = list(official(read(source), "DRCD"))
    random.Random(seed).shuffle(seq)
    stats = Counter()
    docs = []
    keys = {}
    answers = {}
    groups = {
        "地理环境": "地區|地區|海拔|河流|氣候|山脈|島|海洋|平原|地理|海岸|土地",
        "历史社会": "歷史|政府|國王|戰爭|軍隊|朝代|皇帝|總統|國家|軍事|政治",
        "语言文化": "文字|語言|語|文學|文化|音樂|藝術|作品|作者|創作|表演",
        "技术科学": "系統|電腦|技術|計算|軟體|科學|實驗|理論|資料|研究|數學",
        "生命健康": "動物|植物|細胞|生物|醫|患者|症狀|疾病|基因|健康",
        "社会服务": "行政|公共|社會|法律|組織|宗教|教會|機構|協會|城市|地方|運動",
    }
    for title, t, qs in seq:
        if (
            len(t) < 190
            or len(qs) < 3
            or FORBID.search(t)
            or any(FORBID.search(u["query"]) for u in qs)
        ):
            stats["quality"] += 1
            continue
        if (
            norm(title) in titles
            or re.sub(r"\d+", "N", norm(t.replace(title, ""))) in templates
        ):
            stats["registered"] += 1
            continue
        gg = grams(t)
        if not gg or any(
            n >= 0.3 * min(len(gg), counts[i])
            for i, n in Counter(i for g in gg for i in index.get(g, ())).items()
        ):
            stats["near"] += 1
            continue
        # exact normalized query duplicates cannot pass
        if any(norm(v["query"]) in used for v in qs[:4]) or len(
            {norm(v["query"]) for v in qs[:4]}
        ) != len(qs[:4]):
            stats["question"] += 1
            continue
        put(title, t)
        scores = {k: len(re.findall(v, title * 3 + t[:500])) for k, v in groups.items()}
        sector = max(scores, key=scores.get)
        if not scores[sector] or sum(d["sector"] == sector for d in docs) >= per_topic:
            continue
        k = f"{prefix}{len(docs) + 1:03}"
        docs.append(
            {
                "id": k,
                "sector": sector,
                "text": t,
                "questions": [u["query"] for u in qs[:2]],
                "group": "DRCD",
                "panel": False,
                "vector": False,
            }
        )
        used.update(norm(v["query"]) for v in qs[:4])
        keys[k] = {"title": title, "source": sha(source)}
        answers[k] = {"hidden": qs[2:4], "design": qs[:2]}
        if len(docs) == (total or per_topic * len(groups)):
            break
    print(len(docs), stats, Counter(x["sector"] for x in docs))
    freeze(
        dest,
        {"design.json": docs, "hidden-local.json": answers, "keys-local.json": keys},
    )
    save(
        dest.parent / "pretrain-isolation.json",
        {
            "at": now(),
            "purpose": "专项自然留出评测专用。禁止模型训练、校准和特征学习访问。未按效果筛选。",
            "n": len(docs),
            "exclude": stats,
            "strata": Counter(z["sector"] for z in docs),
            "hashes": {x.name: sha(x) for x in dest.glob("*.json")},
        },
    )


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
