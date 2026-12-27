"""Collect revision-addressed Chinese wiki text with an incremental local ledger."""

import argparse
import json
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from threading import Event
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from geo.build_strategy import fingerprint
from scripts.geo_research_runner import store

WIKI = "zh.wikipedia.org"
TRAVEL = "zh.wikivoyage.org"
AGENT = "UniversalGEOResearch/1.0 (https://github.com/lym2128094758/Universal-GEO)"
GROUPS = {
    "education": "高等教育 大学 专科教育 基础教育 职业教育 成人教育 在线教育 远程教育 学徒制 学位 硕士 博士 专业学位 继续教育 人力资源发展 学习管理系统 慕课 教育技术 教师资格证 中华人民共和国教育 中小学教育 普通高等学校招生全国统一考试",
    "consumer_electronics": "智能手机 平板电脑 笔记本电脑 数码相机 电子书阅读器 智能手表 无线耳机 高清晰度多媒体接口 USB 無線區域網路 藍牙 行動電源 鋰離子電池 液晶顯示器 有機發光二極體 电子纸 固态硬盘 存储卡 路由器 机顶盒 声卡 个人电脑",
    "industrial_equipment": "空氣壓縮機 液壓缸 液壓機 车床 数控机床 工業機器人 變壓器 感應電動機 三相電動機 交流發電機 渦輪機 鍋爐 換熱器 熱泵 真空泵 水泵 流量計 壓力計 输送带 焊接 冲床 齒輪泵",
    "enterprise_software": "企業資源規劃 客戶關係管理 供應鏈管理 知識管理 企業內容管理 軟體即服務 平台即服務 關聯式資料庫 文檔管理系統 工作流 網際網路服務 目錄服務 資料倉儲 商業智慧 軟體測試 版本控制 持續整合 Kubernetes Docker PostgreSQL Apache_Kafka 資料庫管理系統",
    "daily_services": "公共圖書館 郵政 快遞 家政服務 客運 共享單車 便利商店 超級市場 旅館 青年旅舍 自助餐 社區中心 診所 博物館 洗衣店 圖書館 自動售貨機 消費者保護 障礙者權利 公共交通 基礎設施 行動支付",
    "travel": "台北 台中 高雄 台南 新竹 花蓮 台東 嘉義 宜蘭 澎湖 香港 澳門 北京 上海 廣州 深圳 成都 杭州 西安 南京 東京 京都",
}
RESERVE_SOURCE_TITLES = {
    "education": "教學 教育心理學 教育學 教育研究 教師 實習",
    "consumer_electronics": "遊戲機 耳機 電子計算器 投影機 快閃記憶體 相機",
    "industrial_equipment": "內燃機 柴油引擎 汽輪機 壓縮機 發電機 電動機 工業爐 冷凍機 減速機 吊車 離心泵 螺桿壓縮機",
    "enterprise_software": "企業系統 資訊系統 內容管理系統 電子商務 伺服器 資料庫 SQL 物件導向程式設計",
    "daily_services": "公共服務 公交車 出租车 停車場 自行車共享系統 物流 銀行 繳費 電信",
    "travel": "重慶 武漢 蘇州 青島 廈門 福州",
}
LICENSE = "https://creativecommons.org/licenses/by-sa/4.0/"
SKIP_SECTION = re.compile(
    "參考|参考|外部連結|外部链接|參見|参见|注釋|注释|延伸閱讀|延伸阅读|相关条目|相關條目"
)


class Prose(HTMLParser):
    """Render article prose without running markup or downloading linked objects."""

    def __init__(self):
        super().__init__()
        self.skip = []
        self.tag = None
        self.parts = []
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.append(tag)
            return
        values = dict(attrs)
        if tag in {"script", "style", "head", "table", "sup", "math", "figure"} or (
            tag == "div"
            and any(
                x in values.get("class", "") for x in ("navbox", "metadata", "reflist")
            )
        ):
            self.skip.append(tag)
            return
        if (
            tag in {"p", "h2", "h3", "h4", "h5", "h6", "li", "dt", "dd"}
            and self.tag is None
        ):
            self.tag = tag
            self.parts = []

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
            return
        if tag == self.tag:
            value = re.sub(r"\s+", " ", "".join(self.parts)).strip()
            if value:
                self.rows.append((tag, value))
            self.tag = None

    def handle_data(self, data):
        if self.tag and not self.skip:
            self.parts.append(data)


def fetch(root, group, title, *, rate_limit):
    site = TRAVEL if group == "travel" else WIKI
    name = fingerprint(site + "/" + title)[:16]
    target = root / "pages" / f"{name}.json"
    if target.exists():
        row = json.loads(target.read_text(encoding="utf8"))
        if fingerprint(row["html"]) != row["html_sha256"]:
            raise ValueError("existing page snapshot checksum failed")
        return row
    if rate_limit.is_set():
        return {"status": "RATE_LIMIT_RESUME_LATER", "title": title, "sector": group}
    url = f"https://{site}/w/rest.php/v1/page/{quote(title)}/with_html"
    request = Request(url, headers={"User-Agent": AGENT, "Accept": "application/json"})
    for n in range(2):
        try:
            with urlopen(request, timeout=18) as reply:
                if reply.url.split("/")[2] != site:
                    return {
                        "status": "REDIRECTED_DOMAIN",
                        "title": title,
                        "sector": group,
                    }
                payload = json.loads(reply.read(4_500_001))
            if not payload["license"]["url"].startswith(LICENSE):
                return {
                    "status": "LICENSE_UNCONFIRMED",
                    "title": title,
                    "sector": group,
                }
            if len(payload["html"].encode()) > 4_500_000:
                return {
                    "status": "OUTSIDE_LOCAL_RESOURCE_BOUND",
                    "title": title,
                    "sector": group,
                }
            row = {
                "status": "OK",
                "title": payload["title"],
                "site": site,
                "sector": group,
                "page_id": payload["id"],
                "latest": payload["latest"],
                "license": payload["license"],
                "origin_url": f"https://{site}/w/index.php?oldid={payload['latest']['id']}",
                "html": payload["html"],
                "html_sha256": fingerprint(payload["html"]),
            }
            store(target, row)
            return row
        except HTTPError as error:
            if error.code != 429 or not error.headers.get("Retry-After", "").isdigit():
                return {"status": f"HTTP_{error.code}", "title": title, "sector": group}
            if int(error.headers["Retry-After"]) > 50:
                rate_limit.set()
                return {
                    "status": "RATE_LIMIT_RESUME_LATER",
                    "title": title,
                    "sector": group,
                }
            sleep(int(error.headers["Retry-After"]))
        except (URLError, TimeoutError, ValueError, KeyError):
            sleep(2 + n)
    return {"status": "RETRYABLE_SOURCE_ERROR", "title": title, "sector": group}


def projection(page):
    parser = Prose()
    parser.feed(page["html"])
    blocks = []
    places = []
    heading = None
    omit = False
    cursor = 0
    for tag, value in parser.rows:
        if tag.startswith("h"):
            omit = bool(SKIP_SECTION.search(value))
            heading = None if omit else value
        if omit:
            continue
        if tag.startswith("h"):
            rendered = "#" * int(tag[1]) + " " + value
        else:
            rendered = value
        if (
            heading
            and tag == "p"
            and 45 <= len(value) <= 1000
            and (not places or places[-1]["section"] != heading)
        ):
            places.append({"section": heading, "offset": [cursor, cursor + len(value)]})
        blocks.append(rendered)
        cursor += len(rendered) + 2
    return "\n\n".join(blocks), places


def queries(page, refs):
    unique = {row["section"]: row for row in reversed(refs)}
    for row in list(reversed(unique.values()))[:3]:
        yield {
            "family": f"{page['site']}/{page['page_id']}",
            "text": f"{page['title']}的“{row['section']}”一节介绍哪些信息？",
            "template": "FIXED_SOURCE_SECTION_READING",
            "not_query_log": True,
            "answer_scope": row["offset"],
            "source_revision": page["latest"]["id"],
            "valid_semantics_adjudicated": False,
        }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--aggregate", type=Path)
    p.add_argument("--mode", choices=("collect", "report"), default="collect")
    args = p.parse_args()
    (args.out / "pages").mkdir(parents=True, exist_ok=True)
    requests = [
        (group, title)
        for group, names in GROUPS.items()
        for title in (names + " " + RESERVE_SOURCE_TITLES[group]).split()
    ]
    if args.mode == "collect":
        rate_limit = Event()

        def wrapped(job):
            sleep(0.4)
            return fetch(args.out, *job, rate_limit=rate_limit)

        failures = []
        with ThreadPoolExecutor(max_workers=2) as executor:
            for result in executor.map(wrapped, requests):
                if result["status"] != "OK":
                    failures.append(result)
        store(args.out / "failures-local.json", failures)
    received = [
        json.loads(path.read_text(encoding="utf8"))
        for path in sorted((args.out / "pages").glob("*.json"))
    ]
    failures_path = args.out / "failures-local.json"
    failures = (
        json.loads(failures_path.read_text(encoding="utf8"))
        if failures_path.exists()
        else []
    )
    good = []
    known = set()
    authored = []
    duplicate_count = 0
    for page in received:
        family = f"{page['site']}/{page['page_id']}"
        if family in known:
            duplicate_count += 1
            continue
        known.add(family)
        body, spans = projection(page)
        if len(body) < 300 or len(spans) < 2:
            continue
        meta = {k: v for k, v in page.items() if k != "html"}
        generated = list(queries(page, spans))
        if not all(
            0 <= q["answer_scope"][0] < q["answer_scope"][1] <= len(body)
            for q in generated
        ):
            raise ValueError("answer span falls outside local projection")
        good.append(
            meta
            | {
                "family": family,
                "research_text": body,
                "projected_sha256": fingerprint(body),
            }
        )
        authored.extend(generated)
    sectors = defaultdict(list)
    for row in good:
        sectors[row["sector"]].append(row)
    splits = {}
    for rows in sectors.values():
        ordered = sorted(rows, key=lambda r: fingerprint(r["family"]))
        for n, row in enumerate(ordered):
            splits[row["family"]] = "development" if n % 5 < 2 else "held_out"
    for row in good + authored:
        row["split"] = splits[row["family"]]
    store(args.out / "natural-corpus-private-local.json", good)
    store(args.out / "source-backed-queries-private-local.json", authored)
    aggregate = {
        "source_domains": [WIKI, TRAVEL],
        "attempted_source_titles": len(requests),
        "downloaded_revision_html": len(received),
        "article_families_with_minimum_evidence_projection": len(good),
        "duplicate_page_ids_removed": duplicate_count,
        "family_counts_by_topic": dict(Counter(row["sector"] for row in good)),
        "family_splits": dict(Counter(row["split"] for row in good)),
        "source_section_template_queries": len(authored),
        "genuine_logged_queries_in_this_addition": 0,
        "source_failure_types": dict(Counter(row["status"] for row in failures)),
        "full_raw_page_html_saved_locally": True,
        "derived_text_has_excluded_html_tables_and_media": True,
        "cross_source_semantic_near_duplicate_checked": False,
        "human_relevance_annotations": 0,
        "raw_mirror_allowed": False,
        "license_attribution": "CC BY-SA 4.0 snapshot metadata kept per page",
    }
    store(args.out / "aggregate.json", aggregate)
    if args.aggregate:
        store(args.aggregate, aggregate)
    print(json.dumps(aggregate), flush=True)


if __name__ == "__main__":
    main()
