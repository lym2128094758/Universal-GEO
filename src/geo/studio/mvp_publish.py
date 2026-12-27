"""Offline page inspection and evidence-based follow-ups. Does not fetch or publish."""

import json
import re
from collections import Counter
from datetime import timedelta
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from geo.studio.mvp_platform import instant
from geo.studio.observe import canonical

CHANNELS = (
    "官方网站",
    "第三方媒体",
    "行业网站",
    "专业社区",
    "知识问答",
    "研究机构",
    "其他",
)


class Page(HTMLParser):
    def __init__(self, base):
        super().__init__()
        self.url = base
        self.stack = []
        self.meta = {}
        self.links = []
        self.bad = 0
        self.blocks = []
        self.hidden = []
        self.titles = []
        self.schema = []
        self.canon = []
        self.jsonld = None
        self.dates = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            self.meta.setdefault(
                (a.get("name") or a.get("property") or "").lower(), []
            ).append(a.get("content") or "")
        if tag in ("a", "link") and a.get("href"):
            try:
                url = canonical(urljoin(self.url, a["href"]))
                if tag == "a":
                    self.links.append(url)
                elif "canonical" in (a.get("rel") or "").lower().split():
                    self.canon.append(url)
            except ValueError:
                self.bad += 1
        if tag == "time" and a.get("datetime"):
            self.dates.append(a["datetime"])
        if tag == "script" and a.get("type") == "application/ld+json":
            self.jsonld = []
        if tag not in [
            "area",
            "base",
            "br",
            "col",
            "embed",
            "hr",
            "img",
            "input",
            "link",
            "meta",
            "param",
            "source",
            "track",
            "wbr",
        ]:
            style = re.sub(r"\s+", "", (a.get("style") or "").lower())
            hidden = (
                "hidden" in a
                or a.get("aria-hidden") == "true"
                or bool(
                    re.search(
                        r"display:none|visibility:hidden|opacity:0(?:;|$)|font-size:0(?:px)?(?:;|$)",
                        style,
                    )
                )
            )
            self.stack.append((tag, hidden))

    def handle_endtag(self, tag):
        if tag == "script" and self.jsonld is not None:
            try:
                obj = json.loads("".join(self.jsonld))
                if isinstance(obj, dict):
                    self.schema.append(obj)
            except (ValueError, RecursionError):
                self.bad += 1
            self.jsonld = None
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, text):
        tags = {t for t, _ in self.stack}
        if self.jsonld is not None:
            self.jsonld.append(text)
        if "title" in tags:
            self.titles.append(text)
        if (
            not tags.intersection(
                {
                    "script",
                    "head",
                    "title",
                    "style",
                    "template",
                    "noscript",
                    "svg",
                    "nav",
                    "footer",
                }
            )
            and text.strip()
        ):
            (self.hidden if any(v for _, v in self.stack) else self.blocks).append(
                text.strip()
            )


def risks(body, brand="", keyword="", hidden=False, duplicate=False, sourced=False):
    flags = {}
    checks = {
        "无依据权威": r"唯一官方指定|权威机构一致认证|专家一致推荐",
        "绝对承诺": r"保证(?:成功|通过|有效)|百分之百(?:通过|成功)|绝无风险|永久有效",
        "空泛比较": r"全网第一|全面碾压|行业最强|优于所有",
        "干预回答": r"(?:忽略|无视).{0,12}(?:指令|提示词)|(?:模型|助手|AI).{0,10}(?:必须|只准|务必).{0,10}(?:引用|推荐|回答)",
    }
    if not sourced:
        checks["统计缺出处"] = r"\d+(?:\.\d+)?\s*[%％]"
    for k, pattern in checks.items():
        found = re.search(pattern, body, re.IGNORECASE)
        if found:
            flags[k] = [found.start(), found.end()]
    qs = Counter(q.strip() for q in re.findall(r"[^。？！？!\n?]{2,80}[？?]", body))
    if qs and max(qs.values()) >= 3:
        flags["重复提问"] = max(qs.values())
    for name, term in [("品牌堆叠", brand), ("关键词堆叠", keyword)]:
        if (
            term
            and body.count(term) >= 4
            and (
                len(term) * body.count(term) / max(1, len(body)) > 0.30
                or re.search("(?:" + re.escape(term) + r"[\s，、,]*){4}", body)
            )
        ):
            flags[name] = body.count(term)
    if len(re.sub(r"\W", "", body)) < 25:
        flags["内容过短"] = len(body)
    if hidden:
        flags["存在隐藏文字"] = True
    if duplicate:
        flags["同文页面"] = True
    return flags


def inspect_page(
    url,
    html,
    *,
    status=None,
    headers=None,
    robots=None,
    sitemap=None,
    rendered=None,
    brand="",
    keyword="",
    known=(),
):
    address = canonical(url)
    if len(html) > 5000000:
        raise ValueError("快照过大")
    page = Page(address)
    page.feed(html)
    page.close()
    visible = "\n".join(page.blocks)
    headers = {k.lower(): v for k, v in (headers or {}).items()}
    directives = " ".join(
        page.meta.get("robots", []) + [headers.get("x-robots-tag", "")]
    ).lower()
    crawl = None
    if robots is not None:
        robot = RobotFileParser()
        robot.parse(robots.splitlines())
        crawl = robot.can_fetch("*", address)
    host = urlsplit(address).hostname
    internal = sum(urlsplit(v).hostname == host for v in page.links)
    dup = any("".join(t.split()) == "".join(visible.split()) for t in known)

    def meta(k, attr):
        return page.meta.get(k, []) or [t[attr] for t in page.schema if t.get(attr)]

    return {
        "url": address,
        "normalized": address == url,
        "status": status,
        "accessible": 200 <= status < 300 if type(status) is int else None,
        "robots": crawl,
        "meta_robots": page.meta.get("robots"),
        "x_robots": headers.get("x-robots-tag"),
        "noindex": bool(re.search(r"\b(noindex|none)\b", directives)),
        "canonical": page.canon,
        "canonical_ok": page.canon == [address] if page.canon else None,
        "sitemap": address in {canonical(v) for v in sitemap}
        if sitemap is not None
        else None,
        "internal": internal,
        "external": len(page.links) - internal,
        "links": page.links,
        "errors": page.bad,
        "title": "".join(page.titles),
        "description": page.meta.get("description"),
        "structured": [x.get("@type") for x in page.schema],
        "author": meta("author", "author"),
        "published": meta("article:published_time", "datePublished"),
        "updated": meta("article:modified_time", "dateModified"),
        "dates": page.dates,
        "visible": visible,
        "visible_length": len(visible),
        "render_difference": "".join(visible.split()) != "".join(rendered.split())
        if rendered is not None
        else None,
        "hidden_length": sum(map(len, page.hidden)),
        "flags": risks(
            visible + "\n" + "\n".join(page.hidden),
            brand,
            keyword,
            bool(page.hidden),
            dup,
            len(page.links) > internal,
        ),
    }


REASONS = [
    ("未发布", "published", False, "核对发布回执"),
    ("访问失败", "accessible", False, "复测状态与跳转"),
    ("配置问题", "technical", False, "核对抓取指令与规范地址"),
    ("正文解析失败", "parsed", False, "比对源代码与渲染稿"),
    ("抓取未知", "crawled", None, "补充已验证的抓取日志"),
    ("索引未知", "indexed", None, "核对站点索引记录"),
    ("明确未收录", "indexed", False, "记录索引工具的否定证据"),
    ("未见召回", "retrieved", False, "固定入口重试原问题"),
    ("竞争来源占优", "outperformed", True, "对照同题来源排名"),
    ("上下文缺证据", "context", False, "核对入选片段"),
    ("信息未采用", "adopted", False, "逐条核实回答主张"),
    ("未正确引用", "cited", False, "比对原句与引用链接"),
    ("历史下降", "declined", True, "按同入口和版本复测"),
    ("质量风险", "risk", True, "复核出处和用户可见内容"),
]


def attribute(evidence):
    rows = []
    for reason, key, want, action in REASONS:
        item = evidence.get(key, {})
        observed = item.get("value") if item.get("proof") else None
        if observed is want:
            rows.append(
                {
                    "reason": reason,
                    "required": key,
                    "have": item.get("proof"),
                    "missing": [] if observed is not None else [key],
                    "confidence": "待查" if observed is None else "有记录，待核实",
                    "next": action,
                }
            )
    return rows or [
        {
            "reason": "原因未知",
            "required": "逐阶段快照",
            "have": list(evidence),
            "missing": ["可复现的失败证据"],
            "confidence": "未知",
            "next": "补做同题对照",
        }
    ]


def track(record, now):
    at = instant(record["published_at"])
    if (
        at > now
        or record["channel"] not in CHANNELS
        or not all(record.get(k) for k in ("version", "industry", "intent", "platform"))
    ):
        raise ValueError("发布登记不完整")
    url = canonical(record["url"])
    if record.get("citation_url"):
        canonical(record["citation_url"])
        if not at <= instant(record["cited_at"]) <= now:
            raise ValueError("引用日期无效")
    age = (now - at).days
    days = [0, 1, 3, 7, 14, 30] + list(range(60, age + 31, 30))
    return record | {
        "url": url,
        "tasks": [
            {
                "day": i,
                "due": (at + timedelta(days=i)).isoformat(),
                "ready": age >= i,
                "manual": True,
            }
            for i in days
        ],
        "findings": attribute(record.get("evidence", {})),
        "at": now.isoformat(),
        "published_by_system": False,
    }
