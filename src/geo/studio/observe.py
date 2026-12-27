"""Authorized, frozen answer snapshots. URLs are parsed, never fetched."""

import csv
import io
import json
import re
from collections import Counter
from datetime import date
from hashlib import sha256
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

PLATFORMS = (
    "豆包",
    "DeepSeek",
    "Kimi",
    "腾讯元宝",
    "通义千问",
    "文心一言",
    "ChatGPT",
    "Gemini",
)
PRODUCTS = ("Web", "App", "API")
MODES = ("普通问答", "联网搜索", "纯生成", "深度研究")
KEYS = ("platform", "product", "model", "version", "query", "online", "mode")
URL = re.compile(r'https?://[^\s\]）)，。；<>"）)]+')
REF = re.compile(r"\[(\d+)\](?:\((https?://[^)]+)\))?|【(\d+)】")


def canonical(url):
    u = urlsplit(url.strip())
    if u.scheme not in ("https", "http") or not u.hostname or u.username or u.password:
        raise ValueError("invalid source")
    domain = u.hostname.encode("idna").decode().lower().rstrip(".")
    if any(c.isspace() for c in domain):
        raise ValueError("bad host")
    port = (
        ""
        if u.port in (None, 443 if u.scheme == "https" else 80)
        else ":" + str(u.port)
    )
    pairs = [
        (k, v)
        for k, v in parse_qsl(u.query, keep_blank_values=True)
        if not k.lower().startswith("utm_")
    ]
    return urlunsplit((u.scheme, domain + port, u.path or "/", urlencode(pairs), ""))


def snapshot(record, *, local=False):
    r = dict(record)
    for field in ("online", "authorized"):
        if isinstance(r.get(field), str):
            r[field] = {"true": True, "false": False}.get(r[field].lower())
    if r.get("authorized") is not True or not r.get("origin"):
        raise PermissionError("authorization required")
    if not all(
        isinstance(r.get(k), str) and r[k].strip()
        for k in (*KEYS[:5], "answer", "date", "mode")
    ):
        raise ValueError("missing metadata")
    date.fromisoformat(r["date"])
    if (
        r["platform"] not in (("本地模拟GE",) if local else PLATFORMS)
        or r["product"] not in (("Local",) if local else PRODUCTS)
        or (local and r["online"] is not False)
        or r["mode"] not in MODES
        or not isinstance(r["online"], bool)
    ):
        raise ValueError("invalid platform mode")
    if r["mode"] == "联网搜索" and not r["online"]:
        raise ValueError("inconsistent connectivity")
    answer = r["answer"]
    sources = {}
    numbered = {}
    alerts = []

    def add(url, idx=None):
        key = canonical(url)
        if key not in sources:
            sources[key] = {
                "url": key,
                "domain": urlsplit(key).hostname,
                "rank": len(sources) + 1,
                "count": 0,
            }
        if idx is not None:
            if idx in numbered and numbered[idx] != key:
                alerts.append("SOURCE_CONFLICT:" + idx)
                numbered[idx] = None
            else:
                numbered[idx] = key
        return key

    for field in ("sources", "brands"):
        if isinstance(r.get(field), str):
            r[field] = json.loads(r[field] or ("[]" if field == "sources" else "{}"))
    for n, url in enumerate(r.get("sources", []), 1):
        add(url, str(n))
    for m in re.finditer(r"(?m)^\[(\d+)\]:\s*(https?://\S+)", answer):
        add(m[2], m[1])
    for m in URL.finditer(answer):
        add(m[0])
    # Resolve all definitions before attributing the first mention. A later
    # conflicting definition invalidates earlier uses of the same number.
    for m in REF.finditer(answer):
        if m[2]:
            add(m[2], m[1])
    citations = []
    for m in REF.finditer(answer):
        if answer[m.end() :].startswith(":"):
            continue
        num = m[1] or m[3]
        key = numbered.get(num)
        if key and numbered.get(num):
            sources[key]["count"] += 1
        else:
            key = None
            alerts.append("UNRESOLVED:" + num)
        citations.append(
            {
                "id": num,
                "url": key,
                "offset": m.start(),
                "paragraph": answer.count("\n", 0, m.start()) + 1,
                "position": round(m.start() / len(answer), 4),
            }
        )
    # Preserve offsets while excluding destination URLs from visible brand text.
    visible = URL.sub(lambda m: " " * len(m[0]), answer)
    mentions = []
    for brand, aliases in r.get("brands", {}).items():
        names = sorted({brand, *aliases}, key=len, reverse=True)
        if not all(names):
            raise ValueError("empty brand")
        for m in re.finditer("|".join(map(re.escape, names)), visible, re.IGNORECASE):
            p = answer.count("\n", 0, m.start()) + 1
            mentions.append(
                {
                    "brand": brand,
                    "alias": m[0],
                    "offset": m.start(),
                    "paragraph": p,
                    "same_paragraph_citation": any(
                        c["paragraph"] == p and c["url"] for c in citations
                    ),
                    "sentiment": r.get("labels", {})
                    .get(brand, {})
                    .get("sentiment", "UNKNOWN"),
                    "accuracy": r.get("labels", {})
                    .get(brand, {})
                    .get("accuracy", "UNKNOWN"),
                }
            )
    adoption = []
    for quote in r.get("evidence", []):
        if quote:
            adoption.append({"quote": quote, "offset": answer.find(quote)})
    return {
        "raw": r,
        "sha256": sha256(
            json.dumps(r, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest(),
        "sources": list(sources.values()),
        "citations": citations,
        "mentions": mentions,
        "alerts": alerts,
        "exact_adoption": sum(x["offset"] >= 0 for x in adoption) / len(adoption)
        if adoption
        else None,
        "evidence": adoption,
        "citation_counts": dict(Counter(c["url"] for c in citations if c["url"])),
    }


def load_answers(content, fmt, meta):
    if meta.get("authorized") is not True:
        raise PermissionError("import authorization required")
    if fmt == "json":
        rows = json.loads(content)
        if isinstance(rows, dict):
            rows = [rows]
    elif fmt == "csv":
        rows = list(csv.DictReader(io.StringIO(content.lstrip("\ufeff"))))
    elif fmt in ("markdown", "manual"):
        rows = [{"answer": content}]
    else:
        raise ValueError("unknown import")
    if not rows:
        raise ValueError("empty batch")
    return [snapshot({**meta, **r}) for r in rows]


def import_authorized_api(adapter, meta):
    if (
        meta.get("authorized") is not True
        or meta.get("product") != "API"
        or meta.get("platform") not in PLATFORMS
    ):
        raise PermissionError("missing API approval")
    response = adapter(meta["query"])
    return snapshot({**response, **meta})


def trend(items):
    last = {}
    result = []
    for item in sorted(items, key=lambda i: i["raw"]["date"]):
        key = tuple(item["raw"][k] for k in KEYS)
        previous = last.get(key, {})
        ranks = {s["url"]: s["rank"] for s in item["sources"]}
        result.append(
            {
                **dict(zip(KEYS, key, strict=True)),
                "date": item["raw"]["date"],
                "mentions": len(item["mentions"]),
                "resolved": sum(item["citation_counts"].values()),
                "rank_delta": {
                    k: previous[k] - v if k in previous else None
                    for k, v in ranks.items()
                },
            }
        )
        last[key] = ranks
    return result
