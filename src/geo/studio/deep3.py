"""Read-only, extractive research diagnostics. No inferred fact becomes an approval."""

import itertools
import re
from collections import defaultdict
from statistics import mean

from geo.studio.article import analyze, parse_snapshot
from geo.studio.docgraph3 import build_graph
from geo.studio.fact_relations import project as relate_facts
from geo.studio.source_support069 import source_support

VERSION = "research/3.1"
INDUSTRIES = {
    "通用": {},
    "教育": {
        "费用": ["学费", "收费标准"],
        "报名": ["报考", "申请入学"],
        "入学条件": ["招生条件", "报考资格"],
    },
    "零售": {"价格": ["售价", "标价"], "保修": ["质保", "保修期"], "退货": ["退换货"]},
    "公共服务": {"开放时间": ["营业时间", "开馆时间"], "预约": ["预订", "预约登记"]},
}
INTENTS = (
    (
        "时间",
        "日期或时段",
        r"何时|什么时候|时间|哪年|几[点月日]|多久|期限",
        r"\d{1,4}(?:年|月|日|点|时|天|周|分钟|小时|:\d\d)|周[一二三四五六日]|每天",
    ),
    (
        "费用",
        "金额与币种",
        r"费用|学费|多少钱|价格|收费|售价",
        r"免费|\d[\d.,]*\s*(?:万?元|美元|人民币)|[￥¥]\d",
    ),
    (
        "数量",
        "带单位的数值",
        r"多少|多高|几人|比例|增幅|数量",
        r"\d+(?:\.\d+)?\s*(?:%|％|个百分点|人|个|次|名|公里|米|元|万)",
    ),
    (
        "条件",
        "限制或例外",
        r"条件|要求|哪些人|资格|限制|能否|是否|需要什么",
        r"须|需|仅|除|不得|符合|要求|条件|限于|可以|不允许|允许",
    ),
    (
        "步骤",
        "动作或顺序",
        r"如何|怎么|步骤|流程|办法",
        r"通过|请|先|登录|提交|打开|选择|点击|办理|步骤|然后",
    ),
    (
        "地点",
        "地点或渠道",
        r"哪里|何处|地址|地点|在哪",
        r"地址|位于|路|区|馆|楼|大厅|网址|窗口",
    ),
    (
        "比较",
        "不同对象及差异",
        r"对比|比较|哪个好|区别|差异",
        r"相比|相较|高于|低于|不同|而|分别",
    ),
    ("依据", "可定位来源", r"出处|来源|依据|证据", r"https?://|\[\d+\]|来源"),
    (
        "解释",
        "定义或原因",
        r"为什么|原因|是什么|指什么",
        r"因为|由于|指的是|是指|定义|是|原因",
    ),
)
METRICS = (
    ("claim_density", "每千字候选主张数", "条/千字"),
    ("hierarchy_jumps", "跳级标题数", "处"),
    ("conclusion_position", "首个显式结论相对位置", "比例"),
    ("within_repeat", "段内重复句", "句"),
    ("cross_repeat", "跨段重复句", "句"),
    ("citation_coverage", "显式引用覆盖率", "比例"),
    ("evidence_distance", "平均主张与来源距离", "字符"),
    ("mean_length", "平均句长", "字符"),
    ("self_contained", "主体明确的主张占比", "比例"),
    ("quantity_conflicts", "同条件数值冲突候选", "组"),
    ("query_coverage", "有显式引用的匹配子问题占比", "比例"),
)


def ratio(a, b):
    return round(a / b, 4) if b else None


def grams(t):
    parts = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]+", t.lower())
    return {p[i : i + 2] for p in parts for i in range(max(1, len(p) - 1))}


def normalize(t, terms):
    for name, aliases in terms.items():
        for alias in aliases:
            t = t.replace(alias, name)
    return t


def classify(q):
    # Primary purpose is separate from requested evidence type.
    for label, pattern in (
        ("comparison", r"对比|比较|哪个好|区别|差异|相比"),
        ("review", r"怎么样|值得|好不好|靠谱吗|评价|优缺点|体验如何"),
        ("troubleshooting", r"失败|无法|报错|异常|怎么办|解决"),
        ("howto", r"如何|怎么|步骤|流程|办法|准备|规划|办理|操作"),
        ("definition", r"哪些|什么|含义|定义|介绍|适合|指的是"),
    ):
        if re.search(pattern, q):
            return label
    return "unknown"


def parts(q):
    for raw in re.split(r"[？?！!；;\n]|以及|同时|并且|另外", q):
        raw = raw.strip(" ，,、。")
        if not raw:
            continue
        found = [i for i in INTENTS if re.search(i[2], raw)]
        if classify(raw) == "review":
            found = [i for i in found if i[0] != "步骤"] + [
                (
                    "评价",
                    "具体评价和依据",
                    "",
                    "优点|不足|评价|优势|劣势|适合|反馈|体验|效果",
                )
            ]
        if classify(raw) == "howto" and not any(i[0] == "步骤" for i in found):
            found.append(
                (
                    "步骤",
                    "执行方法或准备动作",
                    "",
                    "准备|规划|安排|建议|应当|可以|需要|首先|步骤|练习|办理",
                )
            )
        if not found and classify(raw) == "definition":
            found.append(
                ("解释", "定义、对象或清单", "", "包括|是|有|适合|分为|主要|提供|分别")
            )
        if any(i[0] == "费用" for i in found) and not re.search(
            r"多少人|数量|比例|增幅", raw
        ):
            found = [i for i in found if i[0] != "数量"]
        for intent in found or [("检索", "原文片段", "", r".")]:
            yield raw, intent


def match_queries(g, queries, terms, glossary):
    links = {c["sentence_id"]: c["locator_ids"] for c in g["claims"]}
    by_name = defaultdict(set)
    for official, aliases in glossary.items():
        for a in [official, *aliases]:
            by_name[a.casefold()].add(official)
    for e in g["entities"]:
        if e["canonical"]:
            by_name[e["text"].casefold()].add(e["canonical"])
    rows = [
        (s, grams(normalize(s["text"], terms)))
        for s in g["sentences"]
        if not s["text"].endswith(("？", "?"))
    ]
    results = []
    for qi, q in enumerate(queries):
        active = []
        for raw, (intent, expected, trigger, answer) in parts(q):
            if len(results) >= 100:
                raise ValueError("请将子问题数限制在 100 以内")
            names = {a: values for a, values in by_name.items() if a in raw.casefold()}
            ambiguous = any(len(x) > 1 for x in names.values())
            if names:
                active = sorted(set().union(*names.values()))
            canonical = normalize(raw, terms)
            focus = re.sub(
                r"请问|请介绍|有哪些|具体|多少|什么|怎么|如何|能否|是否|以及|[的和与及呢吗，、]",
                " ",
                canonical,
            )
            tokens = grams(focus)
            options = []
            for s, words in rows:
                if ambiguous or not set(active).issubset(s["subjects"]):
                    continue
                hit = tokens & words
                if not hit or not re.search(answer, s["text"]):
                    continue
                if intent == "费用" and not re.search(
                    r"费用|学费|收费|价格|售价|免费|预算|花费",
                    normalize(s["text"], terms),
                ):
                    continue
                if intent == "依据" and not links.get(s["id"]):
                    continue
                if (
                    intent == "比较"
                    and len(active) < 2
                    and not re.search(r"相比|相较|高于|低于|不同", s["text"])
                ):
                    continue
                if (
                    intent == "数量"
                    and re.search(r"人|名", raw)
                    and not re.search(r"\d+\s*[人名]", s["text"])
                ):
                    continue
                score = len(hit) / len(tokens)
                if score < 0.25:
                    continue
                options.append((score, s))
            options.sort(key=lambda x: (-x[0], x[1]["start"]))
            best = options[0][1] if options else None
            cited = links.get(best["id"], []) if best else []
            gap = (
                "实体别名存在歧义"
                if ambiguous
                else "缺少匹配主体、主题或答案类型"
                if not best
                else "未定位到显式来源"
                if not cited
                else "引用内容与授权待核"
            )
            results.append(
                {
                    "query_index": qi,
                    "purpose": classify(raw),
                    "question": raw,
                    "intent": intent,
                    "answer_type": expected,
                    "rewrite": canonical
                    if canonical != raw
                    else raw + " · " + expected,
                    "entities": active.copy(),
                    "requirements": sorted(tokens),
                    "score": round(options[0][0], 4) if options else 0,
                    "status": "CITED_CANDIDATE"
                    if cited
                    else "TEXT_ONLY"
                    if best
                    else "UNKNOWN",
                    "gap": gap,
                    "sentence_id": best["id"] if best else None,
                    "evidence_ids": cited,
                    "alternatives": [s["id"] for _, s in options[1:4]],
                }
            )
    return results


def conflicts(g):
    buckets = defaultdict(lambda: defaultdict(list))
    for s in g["sentences"]:
        for n in s["quantities"]:
            if not n["subject"] or n["negated"] or n["unit"] in {"年", "月", "日"}:
                continue
            prefix = s["text"][: n["start"] - s["start"]]
            metric = re.search(
                r"(费用|价格|学费|门票|售价|人数|名额|增幅|增长率|时长|距离|容量)(?:为|是|约|达|[:：])?\s*$",
                prefix,
            )
            if not metric:
                continue
            key = (
                n["subject"],
                metric[1],
                re.sub(r"[-\d.]", "", n["normalized"]),
                n["comparator"],
                *(tuple(s[k]) for k in ("conditions", "exceptions", "times")),
            )
            buckets[key][n["normalized"]].append(s["id"])
    return [
        {"subject": k[0], "metric": k[1], "values": dict(v)}
        for k, v in buckets.items()
        if len(v) > 1
    ]


def diagnose(
    text, queries, *, industry="通用", glossary=None, fmt="markdown", article_slots=None
):
    if (
        not isinstance(queries, list)
        or len(queries) > 32
        or any(not isinstance(q, str) or not q.strip() or len(q) > 500 for q in queries)
    ):
        raise ValueError("最多 32 条非空查询，每条不超过 500 字")
    if not isinstance(industry, str) or industry not in INDUSTRIES:
        raise ValueError("未知行业")
    if fmt not in ("markdown", "text"):
        raise ValueError("请先转换为文本或 Markdown")
    snapshot = parse_snapshot(text, fmt)
    g = build_graph(text, glossary, fmt=fmt, _ir=snapshot)
    # Attributions such as "某机构指出" identify speakers, not retrievable documents.
    anchored = set()
    for e in g["evidence"]:
        direct = e["kind"] == "DEFINITION" or bool(
            re.match(r"https?://|据《|(?:资料来源|来源|出处)[：:]", e["text"])
        )
        e["locator"] = (
            "DOCUMENT"
            if direct
            else "ATTRIBUTION_ONLY"
            if not e.get("resolution")
            else e["resolution"]
        )
        if direct:
            anchored.add(e["id"])
    for claim in g["claims"]:
        claim["locator_ids"] = [eid for eid in claim["evidence_ids"] if eid in anchored]
    frozen = analyze(text, queries[0] if queries else "", fmt, _ir=snapshot)["features"]
    matches = match_queries(g, queries, INDUSTRIES[industry], glossary or {})
    risk = conflicts(g)
    seen = defaultdict(set)
    repeats = []
    for s in g["sentences"]:
        key = re.sub(r"[\s，。！？；、,.!?]", "", s["text"]).casefold()
        if len(key) < 6:
            continue
        if seen[key]:
            repeats.append(
                {
                    "kind": "段内" if s["paragraph_id"] in seen[key] else "跨段",
                    "sentence_id": s["id"],
                }
            )
        seen[key].add(s["paragraph_id"])
    levels = [0] + [p["level"] for p in g["sections"]]
    mark = re.search(r"结论[：:]|总之|综上|因此|核心观点|总体而言", text)
    dist = [
        e["distance_chars"]
        for e in g["edges"]
        if e["kind"] == "CITES" and e["target"] in anchored
    ]
    sentences = g["sentences"]
    explicit = {s["id"] for s in sentences if s["subject_method"] == "EXPLICIT"}
    claims = g["claims"]
    values = (
        ratio(len(claims) * 1000, len(text)),
        sum(b > a + 1 for a, b in itertools.pairwise(levels)),
        ratio(mark.start(), len(text)) if mark else None,
        sum(r["kind"] == "段内" for r in repeats),
        sum(r["kind"] == "跨段" for r in repeats),
        ratio(sum(bool(c["locator_ids"]) for c in claims), len(claims)),
        round(mean(dist), 2) if dist else None,
        round(mean(len(s["text"]) for s in sentences), 2) if sentences else None,
        ratio(sum(c["sentence_id"] in explicit for c in claims), len(claims)),
        len(risk),
        ratio(sum(m["status"] == "CITED_CANDIDATE" for m in matches), len(matches)),
    )
    features = {
        k: {
            "name": name,
            "unit": u,
            "value": v,
            "status": "UNKNOWN" if v is None else "RESEARCH_ONLY",
            "version": VERSION,
        }
        for (k, name, u), v in zip(METRICS, values, strict=True)
    }
    return {
        "version": VERSION,
        "industry": industry,
        "graph": g,
        "queries": matches,
        "source_support": source_support(text, snapshot, queries),
        "article_facts": relate_facts(
            text, g, article_slots or (), access_checked=article_slots is not None
        ),
        "candidate_features": features,
        "frozen_features": frozen,
        "conflicts": risk,
        "repeats": repeats,
        "production": False,
    }
