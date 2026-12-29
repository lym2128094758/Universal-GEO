"""Versioned fact graph with anchored evidence. Observations are never grants."""

import re
from datetime import date

from geo.build_strategy import fingerprint
from geo.studio.engine_v3_guard import spans
from geo.studio.engine_v4_oava import relations

VERSION = "bt2-facts.1"
SIGNALS = {
    "alias": "简称|別稱|别名|又称|又稱|全称|全稱",
    "service": "提供|开设|開設|服务于|服務於",
    "eligible_people": "适用|適用|面向|限.{0,8}人|未成年人|年满|年滿",
    "includes": "包括|包含|含有|涵盖|涵蓋",
    "excludes": "不含|不包括|不包含|未包含",
    "billing": "月费|年费|月費|年費|每月|每年|押金|每次|收取|售價|售价|价格|價格",
    "discount": "折扣|优惠|優惠|满减|滿減|差价|優惠價",
    "operating_condition": "在.{1,28}(模式|条件|條件|工况|工況)下|测试温度|測試溫度",
    "policy_time": "生效|有效期|截至|发[布佈]|發[布佈]|年成立",
    "sequence": "之后|之後|先.{0,40}后|先.{0,40}後|事先|下一步|第一步",
    "exception": "除外|例外|除非|另有规定|另有規定",
    "negation": "禁止|不适用|不適用|未曾|不含|不再|並非|并非",
    "cause": "因此|由于|由於|因为|因為|導致|导致|所以|从而",
    "parallel": "分别|分別|并列|並列|各自",
    "conjunction": "同时满足|同時符合|并且|並且|且须|且須",
    "disjunction": "或满足|或者|满足任一|符合任一|任选|任選",
    "revision": "更正为|更正為|修订|修訂|改为|改為|取代|更新为",
    "revocation": "撤销|撤銷|废止|廢止|取消|不再有效|停售|作废",
    "origin": "据[^，。]{2,35}[，：]|據[^，。]{2,35}[，：]|来源[：:]|來源[：:]|资料载明|資料載明",
    "citation": r"《[^》]{2,60}》|\[\^?\d+\]",
}
KINDS = {k: re.compile(pattern) for k, pattern in SIGNALS.items()}
POLARITY = re.compile("不|未|無|无|否定")
INDEPENDENT = re.compile(
    r"^\s*([\u3400-\u9fffA-Za-z0-9·]{2,34}?)(?:的)?(功率|价格|價格|售价|售價|人口|高度|长度|面积|面積|名额|名額|容量|重量|距离|距離)(?:为|為|是)([0-9]+(?:\.[0-9]+)?)([\u3400-\u9fffA-Za-z%]{1,7})。$"
)
DATED = re.compile(r"(自|至|截至|有效至)\s*(\d{4})年(\d{1,2})月(\d{1,2})日")
MENTION = re.compile(r"此|該|该|上述|其中|他|她|它|分別|分别|(?:^|[，、])及")


def bounds(sentence):
    start = end = None
    for m in DATED.finditer(sentence):
        try:
            value = date(*map(int, m.groups()[1:])).isoformat()
        except ValueError:
            continue
        if m[1] == "自":
            start = value
        else:
            end = value
    return start, end


def build(source, source_id, *, authorized_spans=(), as_of=None, model_claims=()):
    if (
        not isinstance(source, str)
        or not source.strip()
        or not isinstance(source_id, str)
        or not source_id
    ):
        raise ValueError("source")
    version = fingerprint(source)
    grants = {tuple(r) for r in authorized_spans}
    nodes = []
    edges = []
    for a, b in spans(source):
        sentence = source[a:b]
        pieces = relations(sentence)
        tags = [k for k, pattern in KINDS.items() if pattern.search(sentence)]
        n = INDEPENDENT.fullmatch(sentence)
        first = pieces[0] if pieces else {}
        start, end = bounds(sentence)
        subjects = [p["subject"] for p in pieces if p.get("subject")]
        subject = n[1] if n else subjects[0] if subjects else None
        if MENTION.match(sentence) or not subject:
            unresolved = True
        else:
            unresolved = bool(
                not n and (len(pieces) != 1 or first.get("unresolved") or tags)
            )
        expired = bool(as_of and end and as_of > end)
        relation_ids = [version[:12] + ":" + str(a) + ":" + k for k in tags]
        anchor = f"{version[:12]}:{a}:{b}"
        fact = {
            "fact_id": anchor,
            "subject": subject,
            "predicate": n[2] if n else first.get("predicate"),
            "object": first.get("object"),
            "value": [n[3]] if n else [v for p in pieces for v in p["value"]],
            "unit": [n[4]] if n else [u for p in pieces for u in p["unit"]],
            "comparison": [x for p in pieces for x in p["comparison"]],
            "polarity": "negative_or_mixed"
            if POLARITY.search(sentence)
            else "affirmed",
            "qualifier": [x for p in pieces for x in p["scope"]],
            "condition": [x for p in pieces for x in p["conditions"]],
            "scope": tags,
            "time": [x for p in pieces for x in p["time"]],
            "location": [x for p in pieces for x in p["location"]],
            "valid_from": start,
            "valid_until": end,
            "source_id": source_id,
            "source_span": (a, b),
            "supports": [(a, b)],
            "authorization": (a, b) in grants,
            "confidence": "typed_literal" if n else "observation",
            "review_state": "expired"
            if expired
            else "review"
            if unresolved
            else "anchored",
            "relations": relation_ids,
            "text": sentence,
        }
        nodes.append(fact)
        edges.extend(
            {
                "id": eid,
                "kind": kind,
                "fact": anchor,
                "target": None,
                "source_span": (a, b),
                "proven": False,
            }
            for eid, kind in zip(relation_ids, tags, strict=True)
        )
    subjects = {}
    for fact in nodes:
        if fact["confidence"] == "typed_literal":
            subjects.setdefault((fact["subject"], fact["predicate"]), []).append(fact)
    for distinct in subjects.values():
        values = {tuple(f["value"] + f["unit"]) for f in distinct}
        if len(values) > 1:
            for f in distinct:
                f["review_state"] = "conflict"
    suggestions = []
    lookup = {tuple(f["source_span"]): f for f in nodes}
    for claim in model_claims:
        if (
            not isinstance(claim, dict)
            or set(claim) != {"span", "quote", "type"}
            or not isinstance(claim["span"], (list, tuple))
            or len(claim["span"]) != 2
            or any(type(i) is not int for i in claim["span"])
        ):
            continue
        node = lookup.get(tuple(claim["span"]))
        if (
            node
            and claim["quote"] == node["text"]
            and isinstance(claim["type"], str)
            and claim["type"] in KINDS
        ):
            suggestions.append(
                {
                    "fact": node["fact_id"],
                    "type": claim["type"],
                    "authorization": False,
                    "review_state": "review",
                }
            )
    return {
        "version": VERSION,
        "source_id": source_id,
        "article_version": version,
        "facts": nodes,
        "edges": edges,
        "suggestions": suggestions,
    }
