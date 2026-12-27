"""Local evidence registry. No network, no automatic promotion."""

import csv
import io
import json
import math
import re
import zipfile
from collections import Counter
from datetime import UTC, datetime, timedelta
from statistics import mean
from xml.etree import ElementTree as ET

from geo.build_lifecycle.drift import monitor
from geo.studio.observe import PLATFORMS, snapshot

SITES = (*PLATFORMS, "本地模拟GE")
FIELDS = [
    "platform",
    "product",
    "model",
    "version",
    "mode",
    "online",
    "observed_at",
    "session",
    "settings",
    "industry",
    "intent",
    "article_type",
    "strategy",
    "operation",
    "query",
    "answer",
    "sources",
    "origin",
    "authorized",
    "source_type",
    "brand",
    "adopted",
    "correct",
    "gain",
    "non_target",
    "reviewed",
]
SCOPE = [
    "platform",
    "product",
    "model",
    "version",
    "mode",
    "online",
    "settings",
    "industry",
    "intent",
    "article_type",
    "strategy",
    "operation",
]


def instant(v):
    x = datetime.fromisoformat(v)
    if x.tzinfo is None:
        raise ValueError("观测时间需要时区")
    return x.astimezone(UTC)


def sheet(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        if len(z.infolist()) > 150 or sum(f.file_size for f in z.infolist()) > 8000000:
            raise ValueError("Workbook too large")

        def xml(path):
            b = z.read(path)
            if b"\x00" in b or b"<!" in b:
                raise ValueError("Unsafe XML")
            return ET.fromstring(b)

        strings = (
            [
                "".join(n.text or "" for n in e.findall(".//{*}t"))
                for e in xml("xl/sharedStrings.xml")
            ]
            if "xl/sharedStrings.xml" in z.namelist()
            else []
        )
        rows = []
        for row in xml("xl/worksheets/sheet1.xml").findall(".//{*}row"):
            values = {}
            for cell in row.findall("{*}c"):
                key = re.fullmatch(r"([A-Z]{1,2})[0-9]+", cell.attrib["r"])[1]
                if key in values or cell.find("{*}f") is not None:
                    raise ValueError("请粘贴值，禁止公式")
                v = cell.findtext("{*}v", "")
                kind = cell.get("t")
                if kind == "s":
                    v = strings[int(v)]
                if kind == "inlineStr":
                    v = "".join(t.text or "" for t in cell.findall(".//{*}t"))
                if kind == "b":
                    v = "true" if v == "1" else "false"
                values[key] = v
            if any(values.values()):
                rows.append(values)
        if not rows or len(set(rows[0].values())) != len(rows[0]):
            raise ValueError("表头无效")
        return [{v: r.get(k, "") for k, v in rows[0].items()} for r in rows[1:]]


def ingest(blob, fmt, now):
    if len(blob) > 2000000:
        raise ValueError("最多2MB")
    if fmt == "xlsx":
        rows = sheet(blob)
    elif fmt == "csv":
        reader = csv.DictReader(io.StringIO(blob.decode("utf-8-sig")))
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(
            reader.fieldnames
        ):
            raise ValueError("重复列")
        rows = list(reader)
    elif fmt in ("manual", "json"):
        rows = json.loads(blob)
        if isinstance(rows, dict):
            rows = [rows]
    else:
        raise ValueError("format")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 500:
        raise ValueError("每批1至500条")
    results = []
    for r in rows:
        if (
            not isinstance(r, dict)
            or any(
                not isinstance(r.get(k), str)
                for k in (
                    *(set(SCOPE) - {"online"}),
                    "session",
                    "observed_at",
                    "query",
                    "origin",
                    "answer",
                )
            )
            or set(r) - set(FIELDS)
            or not all(
                str(r.get(k, "")).strip()
                for k in (*SCOPE, "session", "observed_at", "origin", "query", "answer")
            )
        ):
            raise ValueError("记录或字段缺失")
        at = instant(r["observed_at"])
        if at > now:
            raise ValueError("观测时间晚于登记")
        platform = r["platform"]
        local = platform == SITES[-1]
        if local and (r["product"] != "Local" or str(r["online"]).lower() != "false"):
            raise ValueError("本地引擎不可联网")
        args = {
            k: r[k]
            for k in (
                "platform",
                "product",
                "model",
                "version",
                "mode",
                "online",
                "query",
                "answer",
                "origin",
                "authorized",
            )
        }

        detail = snapshot(
            args
            | {
                "date": at.date().isoformat(),
                "sources": r.get("sources") or [],
                "brands": {r["brand"]: []} if r.get("brand") else {},
            },
            local=local,
        )
        detail.pop("raw")
        detail.pop("sha256")
        row = {k: r[k] for k in (*SCOPE, "query", "session", "origin", "answer")}
        for key in ("adopted", "correct", "reviewed", "online"):
            flag = str(r.get(key, "")).lower()
            if flag not in ("true", "false", "", "unknown"):
                raise ValueError("布尔值无效")
            row[key] = {"true": True, "false": False, "": None, "unknown": None}[flag]
        for key in ("gain", "non_target"):
            val = r.get(key)
            row[key] = None if val in ("", None, "UNKNOWN") else float(val)
            if row[key] is not None and not -1 <= row[key] <= 1:
                raise ValueError("收益范围")
        results.append(
            row
            | detail
            | {
                "authorized": True,
                "source_type": r.get("source_type") or "UNKNOWN",
                "observed_at": at.isoformat(),
                "recorded_at": now.isoformat(),
                "expires": (at + timedelta(days=30)).isoformat(),
            }
        )
    return results


def evaluate(rows, scope, at):
    items = {}
    for r in rows:
        if any(
            r.get(k) != scope.get(k) or r.get(k) in ("UNKNOWN", "", None) for k in SCOPE
        ):
            continue
        if (
            r.get("authorized") is not True
            or r.get("reviewed") is not True
            or r.get("alerts")
            or r.get("gain") is None
            or r.get("non_target") is None
        ):
            continue
        if (
            not instant(r["observed_at"])
            <= instant(r["recorded_at"])
            <= at
            < instant(r["expires"])
        ):
            continue
        key = r["query"].strip().casefold()
        if key not in items or items[key]["observed_at"] < r["observed_at"]:
            items[key] = r
    v = sorted(items.values(), key=lambda x: x["observed_at"])
    n = len(v)
    res = {
        "n": n,
        "state": "UNKNOWN",
        "gain": None,
        "action": "补录或复查",
        "production_change": False,
    }
    if not n:
        return res
    weights = [
        2 ** (-((at - instant(r["observed_at"])).total_seconds() / 86400) / 14)
        for r in v
    ]
    res.update(
        last=v[-1]["observed_at"],
        gain=sum(r["gain"] * w for r, w in zip(v, weights, strict=True)) / sum(weights),
        worst=min(r["non_target"] for r in v),
        uncertainty=min(2, math.sqrt(2 * math.log(40) / n)),
        citations=sum(len(r["citations"]) for r in v),
    )
    if n >= 5:
        res.update(state="RESEARCH", action="人工复验")
    if n >= 40 and len({r["gain"] for r in v[:-20]}) > 1:
        res["drift"] = monitor(
            [-r["gain"] for r in v[:-20]], [-r["gain"] for r in v[-20:]]
        )
        if any(res["drift"][k]["alerts"] for k in ("EWMA", "WINDOW", "CUSUM")):
            res.update(state="HOLD", action="生成该平台复核工单，建议暂停并重新验证")
    return res


def recommend(rows, scopes, weights, at):
    if not scopes:
        return {"mode": "通用", "reason": "未指定平台"}
    if (
        len(scopes) != len(weights)
        or len({s["platform"] for s in scopes}) != len(scopes)
        or any(
            type(x) not in (int, float) or not math.isfinite(x) or x <= 0
            for x in weights
        )
        or not math.isfinite(sum(weights))
    ):
        raise ValueError("平台或权重无效")
    out = {s["platform"]: evaluate(rows, s, at) for s in scopes}
    if any(
        v["state"] != "RESEARCH" or v["worst"] < 0 or v["gain"] < 0
        for v in out.values()
    ):
        return {
            "mode": "通用",
            "reason": "证据不足、过期、漂移或平台与非目标风险",
            "profiles": out,
        }
    return {
        "mode": "单平台" if len(out) == 1 else "多平台",
        "profiles": out,
        "weighted": sum(
            v["gain"] * x / sum(weights)
            for v, x in zip(out.values(), weights, strict=True)
        ),
        "min_gain": min(v["gain"] for v in out.values()),
        "reason": "仅供人工比较，未更新策略",
    }


def calibration(a, b, k=3):
    if k < 1:
        raise ValueError("k")
    x, y = [list(dict.fromkeys(r["sources"])) for r in (a, b)]
    common = set(x) & set(y)
    n = len(common)
    left, right = [[v for v in s if v in common] for s in (x, y)]
    discord = sum(
        right.index(l) > right.index(r)
        for i, l in enumerate(left)
        for r in left[i + 1 :]
    )

    def overlap(s, t):
        return len(s & t) / len(s | t) if s | t else None

    p, q = Counter(a["sources"]), Counter(b["sources"])
    return {
        "shared": n,
        "jaccard": overlap(set(x), set(y)),
        "top_k": len(set(x[:k]) & set(y[:k])) / max(len(x[:k]), len(y[:k]))
        if x or y
        else None,
        "spearman": 1
        - 6
        * sum((i - right.index(v)) ** 2 for i, v in enumerate(left))
        / (n * (n * n - 1))
        if n > 1
        else None,
        "kendall": 1 - 4 * discord / (n * (n - 1)) if n > 1 else None,
        "tv": sum(abs(p[v] / p.total() - q[v] / q.total()) for v in p.keys() | q.keys())
        / 2
        if p and q
        else None,
        "position": mean(abs(x.index(v) - y.index(v)) for v in common) if n else None,
        "answer_overlap": overlap(set(a["answer"]), set(b["answer"])),
        "direction": (a["gain"] > 0) - (a["gain"] < 0)
        == (b["gain"] > 0) - (b["gain"] < 0)
        if a.get("gain") is not None and b.get("gain") is not None
        else None,
    }


PROBES = {
    "教育": "社区夜校退课",
    "消费电子": "耳机续航测试",
    "工业设备": "冷却泵保养",
    "企业软件": "工单系统导出",
    "生活服务": "上门维修取消",
    "旅游": "博物馆预约",
}


def tasks(day, cycle, platform):
    if cycle not in ("weekly", "monthly", "alert") or platform not in SITES:
        raise ValueError("schedule")
    picks = list(PROBES.items())
    if cycle == "weekly":
        picks = [picks[day.isocalendar().week % 6]]
    return [
        {
            "industry": g,
            "query": q,
            "kind": kind,
            "due": str(day),
            "platform": platform,
            "manual": True,
        }
        for g, topic in picks
        for kind, q in zip(
            ("固定", "同义", "滚动"),
            (
                topic + "有哪些限制？",
                "办理或进行" + topic + "时要注意哪些条件？",
                day.strftime("%Y年%m月") + topic + "的现行规则是什么？",
            ),
            strict=True,
        )
    ]
