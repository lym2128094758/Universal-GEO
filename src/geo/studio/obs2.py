"""Read-only historical projections and opt-in eight-platform synthetic import."""

import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
from urllib.parse import urlsplit

from sqlalchemy import text

from geo.studio.observe import PLATFORMS, canonical, snapshot

ARCHIVE = "_offline_observation_" + ("_" * 80)
PANEL = "豆包百题 · 历史回查"
GIVEN = "豆包单题 · 给定材料"
DEMO = "八平台 · 合成演练"
UNKNOWN = "UNKNOWN"
BRANDS = {"新东方": ["新东方在线", "新东方网", "新东方教育"]}
META = {
    "platform": "豆包",
    "product": UNKNOWN,
    "model": UNKNOWN,
    "version": UNKNOWN,
    "mode": UNKNOWN,
    "online": UNKNOWN,
    "origin": "历史内部研究",
    "usage": "LOCAL_METADATA_ONLY",
    "publication": False,
    "training": False,
    "causal": False,
}


def digest(value):
    return sha256(value.encode()).hexdigest()


def require(flag, message):
    if not flag:
        raise ValueError(message)


def parse_panel(data):
    """Read the already adjudicated columns only. Do not retain queries or links."""
    require("内部链接" in data and "2026 年 12 月 9 日" in data, "历史来源未确认")
    links = set()
    results = []
    category = None
    for line in data.splitlines():
        if line.startswith("## "):
            category = line[3:].strip()
        if not line.startswith("| [Q"):
            continue
        bits = [i.strip() for i in line.split("|")]
        require(len(bits) == 7, "表格结构变化")
        _, head, query, mention, panel, online, _ = bits
        match = re.fullmatch(r"\[Q(\d+)\]\((https://[^)]+)\)", head)
        require(
            match and int(match[1]) == len(results) + 1 and match[2] not in links,
            "题号重复或来源无效",
        )
        links.add(match[2])
        require(
            category and query and mention in ("是", "否") and panel in ("有", "无"),
            "未识别历史列",
        )
        visible = re.fullmatch(r"是（(\d+)/(\d+)）", online)
        require(visible or online == "未显示", "未识别检索面板")
        results.append(
            META
            | {
                "dataset": PANEL,
                "id": "Q" + match[1],
                "group": category,
                "date": "2026-12-09",
                "query_sha256": digest(query),
                "prompt_names_brand": "新东方" in query,
                "strict_mention": mention == "是",
                "target_panel": panel == "有",
                "search_indicator": True if visible else UNKNOWN,
                "keywords": int(visible[1]) if visible else None,
                "source_cards": int(visible[2]) if visible else None,
                "citation": None,
                "brand_count": None,
                "sources": None,
                "answer": None,
            }
        )
    require(
        len(results) == 100 and len({r["query_sha256"] for r in results}) == 100,
        "百题不完整",
    )
    return results


def project_trial(raw, given, questions, pages):
    """Validate trial provenance, answer, question and original source order as a unit."""
    require(
        len(raw) == len(given) == 10 and len(questions) == 1 and len(pages) == 5,
        "试跑文件不完整",
    )
    q = questions[0]
    require(q["id"] == "q015_v3" and q["target"] == "p023", "试跑身份不匹配")
    page_map = {p["id"]: canonical(p["url"]) for p in pages}
    require(
        set(page_map) == set(q["candidates"]) and len(page_map) == 5, "网页清单不一致"
    )
    links = {r["result"]["text"]: r for r in given}
    require(
        len(links) == 10 and {r["text"] for r in raw} == set(links), "回答关联不唯一"
    )
    seen = set()
    blocks = defaultdict(set)
    results = []
    for item in raw:
        answer = item["text"]
        pos = item["position"]
        switch = item["switch"]
        source = links[answer]
        key = (switch, pos)
        stamp = datetime.fromisoformat(item["observed_at"])
        require(
            item["engine"] == "豆包"
            and item["entry"] == "豆包网页版"
            and item["question"] == q["id"]
            and item["web_search_triggered"] is False
            and item["repeat"] == 1
            and stamp.date().isoformat() == "2026-12-11"
            and stamp.utcoffset() is not None
            and source["result"]["observed_at"] == item["observed_at"]
            and source["status"] == "ok"
            and source["task"]
            == [
                q["id"],
                switch,
                pos,
                item["engine"],
                item["entry"],
                1,
                item["rewrite_id"],
            ]
            and key not in seen
            and switch in ("base", "结构化摘要")
            and type(pos) is int
            and 1 <= pos <= 5,
            "试跑参数不匹配",
        )
        seen.add(key)
        order = q["candidates"].copy()
        target = order.index(q["target"])
        order[target], order[pos - 1] = order[pos - 1], order[target]
        messages = source["request"]["messages"]
        require(
            messages[-1]["content"] == q["text"]
            and source["request"]["context"]["target_url"] == page_map[q["target"]],
            "试跑题面或目标不匹配",
        )
        chunks = re.split(r"(?m)^来源 [1-5]\r?$", messages[0]["content"])[1:]
        require(len(chunks) == 5, "试跑候选数量发生变化")
        candidates = []
        for rank, (key, chunk) in enumerate(zip(order, chunks, strict=True), 1):
            blocks[key, switch if key == q["target"] else "common"].add(
                digest(chunk.strip())
            )
            url = page_map[key]
            candidates.append(
                {
                    "id": key,
                    "rank": rank,
                    "target": key == q["target"],
                    "domain": urlsplit(url).hostname,
                    "url_sha256": digest(url),
                    "count": 0,
                }
            )
        citations = []
        for m in re.finditer(r"【来源\s*\d+(?:[，、,]\s*(?:来源\s*)?\d+)*】", answer):
            for n in re.findall(r"\d+", m[0]):
                require(1 <= int(n) <= 5, "来源编号无法定位")
                row = candidates[int(n) - 1]
                row["count"] += 1
                citations.append(
                    {
                        "source": row["id"],
                        "rank": row["rank"],
                        "domain": row["domain"],
                        "offset": m.start(),
                        "paragraph": answer.count("\n", 0, m.start()) + 1,
                        "relative": round(m.start() / len(answer), 6),
                    }
                )
        # The archived search indicator is observed. Network transport is unknown.
        mentions = [
            {
                "alias": m[0],
                "offset": m.start(),
                "paragraph": answer.count("\n", 0, m.start()) + 1,
            }
            for m in re.finditer("新东方在线|新东方教育|新东方网|新东方", answer)
        ]
        results.append(
            META
            | {
                "dataset": GIVEN,
                "id": item["run_name"],
                "date": stamp.date().isoformat(),
                "timestamp": item["observed_at"],
                "mode": item["ui_mode"],
                "product": "Web",
                "query_sha256": digest(q["text"]),
                "answer_sha256": digest(answer),
                "answer": None,
                "search_indicator": False,
                "target_rank": pos,
                "target_cited": candidates[pos - 1]["count"] > 0,
                "condition": switch,
                "sources": candidates,
                "citations": citations,
                "mentions": mentions,
                "brand_count": len(mentions),
                "citation": bool(citations),
            }
        )
    require(
        len(blocks) == 6
        and all(len(v) == 1 for v in blocks.values())
        and len({next(iter(v)) for v in blocks.values()}) == 6,
        "候选位置发生混淆",
    )
    return results


def fixtures():
    """Explicitly synthetic. Simulate two dates per platform, never infer availability."""
    batch = []
    for i, platform in enumerate(PLATFORMS):
        for day in [1, 2]:
            mention = "松溪中心" if (i + day) % 2 else "该机构"
            url = (
                "https://library.example.org/rules"
                if day == 1
                else "https://notice.example.org/info"
            )
            urls = [url, "https://example.org/book"]
            answer = mention + "提供馆藏服务。" + (" [1]" if (i + day) % 3 else "")
            batch.append(
                {
                    "platform": platform,
                    "product": "Web",
                    "model": "SYNTHETIC",
                    "version": "fixture-1",
                    "query": "松溪阅览中心提供什么服务？",
                    "date": f"2026-01-0{day}",
                    "online": True,
                    "mode": "联网搜索",
                    "answer": answer,
                    "sources": urls,
                    "brands": {"松溪阅览中心": ["松溪中心"]},
                    "origin": "SYNTHETIC_FIXTURE",
                    "authorized": True,
                }
            )
    return batch


def import_demo(batch, confirmed):
    if (
        confirmed is not True
        or not isinstance(batch, list)
        or json.dumps(batch, sort_keys=True) != json.dumps(fixtures(), sort_keys=True)
    ):
        raise PermissionError("仅接受未改动的合成样本")
    result = []
    for r in batch:
        s = snapshot(r)
        result.append(
            {
                "dataset": DEMO,
                "id": s["sha256"],
                "date": r["date"],
                "query_sha256": digest(r["query"]),
                **{
                    k: r[k]
                    for k in (
                        "platform",
                        "product",
                        "model",
                        "version",
                        "online",
                        "mode",
                        "answer",
                        "origin",
                    )
                },
                "search_indicator": True,
                "citation": bool(s["citation_counts"]),
                "mentions": s["mentions"],
                "brand_count": len(s["mentions"]),
                "citations": s["citations"],
                "sources": s["sources"],
                "usage": "SYNTHETIC",
                "causal": False,
                "publication": False,
                "training": False,
            }
        )
    return result


def persist(store, space, items):
    """Atomic, append-only and idempotent against the source ID, even under concurrent imports."""
    with store.engine.begin() as db:
        added = 0
        for row in items:
            name = digest(row["dataset"] + "/" + row["id"])
            args = {
                "s": space,
                "n": name,
                "v": json.dumps(row, ensure_ascii=False, allow_nan=False),
            }
            result = db.execute(
                text("""INSERT INTO geo_studio.records (space,kind,name,body,revision)
                VALUES (:s,'obs2',:n,CAST(:v AS jsonb),1) ON CONFLICT DO NOTHING RETURNING name"""),
                args,
            )
            if result.first():
                added += 1
            elif not db.execute(
                text("""SELECT 1 FROM geo_studio.records WHERE space=:s AND kind='obs2'
                        AND name=:n AND body=CAST(:v AS jsonb) AND revision=1"""),
                args,
            ).first():
                raise ValueError("同一来源的内容不同，已撤销本批次")
        return {"added": added, "duplicates": len(items) - added}


def summarize(items):
    """Group by dataset and collection context. Missing observations are never negative labels."""
    names = (
        "dataset",
        "date",
        "platform",
        "product",
        "mode",
        "model",
        "version",
        "online",
    )
    grouped = defaultdict(list)
    for r in items:
        grouped[tuple(r[k] for k in names)].append(r)
    result = []
    for key, group in sorted(grouped.items()):

        def total(field, group=group):
            values = [i[field] for i in group if i.get(field) not in (None, UNKNOWN)]
            return sum(values) if values else None

        def observed(*fields, group=group):
            return [
                r for r in group if all(r.get(k) not in (None, UNKNOWN) for k in fields)
            ]

        row = dict(zip(names, key, strict=True))
        display = observed("search_indicator")
        row["displayed_n"] = len(display)
        row["displayed"] = (
            sum(r["search_indicator"] is True for r in display) if display else None
        )
        if row["dataset"] == PANEL:
            paired = observed("target_panel", "strict_mention")
            row.update(
                mention=total("strict_mention"),
                panel=total("target_panel"),
                panel_only=sum(
                    r["target_panel"] and not r["strict_mention"] for r in paired
                )
                if paired
                else None,
                paired_n=len(paired),
                named=total("prompt_names_brand"),
                keywords=total("keywords"),
                source_cards=total("source_cards"),
                citation=None,
                mention_only=None,
                citation_only=None,
                domains=None,
            )
        else:
            paired = observed("brand_count", "citation")
            known = observed("brand_count")
            row.update(
                mention=sum(bool(r["brand_count"]) for r in known) if known else None,
                mention_n=len(known),
                paired_n=len(paired),
                mentions=total("brand_count"),
                citation=total("citation"),
                target_cited=total("target_cited"),
                mention_only=sum(
                    bool(r["brand_count"]) and not r["citation"] for r in paired
                )
                if paired
                else None,
                citation_only=sum(
                    not r["brand_count"] and r["citation"] for r in paired
                )
                if paired
                else None,
                domains=Counter(
                    urlsplit(c["url"]).hostname
                    for r in group
                    for c in r["citations"]
                    if c["url"]
                )
                if row["dataset"] == DEMO
                else Counter(c["domain"] for r in group for c in r["citations"]),
            )
        result.append(row | {"n": len(group)})
    return result


def install(app, store):
    def check(space):
        if not space or not store.read("_", "project", space):
            raise PermissionError()

    @app.get("/api/obs2")
    def get(space: str):
        check(space)
        history = [v["body"] for v in store.read(ARCHIVE, "obs2")]
        demo = [v["body"] for v in store.read(space, "obs2")]
        items = sorted(
            history + demo,
            key=lambda r: (r["dataset"], r["date"], r.get("timestamp", ""), r["id"]),
        )
        return {
            "datasets": [PANEL, GIVEN, DEMO],
            "items": items,
            "stats": summarize(items),
            "fixture": fixtures(),
        }

    @app.post("/api/obs2")
    def add(p: dict):
        check(p["space"])
        return persist(store, p["space"], import_demo(p["batch"], p["confirmed"]))
