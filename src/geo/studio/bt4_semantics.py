"""Source-bound question contracts and independent evidence deletion probes.

A support verdict covers the visible source only. It conveys no editorial grant.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from geo.build_strategy import fingerprint
from geo.studio.bt3_facts import build
from geo.studio.engine_v3_guard import spans

VERSION = "bt4-semantics.2"
_SENT = re.compile(r"[^。！？!?\r\n]+[。！？!?]?")
_REVOKED = re.compile(
    r"撤销|撤銷|撤回|撤令|取消|失效|作废|作廢|已过期|已過期|不再|终止|終止|废止|廢止|更正|调整为|改为|改為"
)
_SCOPE = re.compile(
    r"仅限|僅限|除外|除非|例外|不含|只有|仅在|僅在|仅适用|須|必须|不得|不适用|另收|另付|有效期|截止|截至|限于|限於"
)
_UNCERTAIN = re.compile(
    r"不会|不會|不曾|不在|不是|非位于|尚未|未曾|绝不|絕不|并非|並非|未获|无法|無法|禁止|否认|否認|计划|計劃|建议|建議|预计|預計|可能|据称|據稱|传闻|傳聞|疑似|假如|如果|据说|據說|拟于|擬於|将于|將於|[？?]"
)
_HISTORY = re.compile(
    "原价|原價|历史|歷史|曾经|曾經|曾为|曾為|过去|過去|旧版|舊版|原为|原為|此前|当时|當時"
)
_CURRENT = re.compile("目前|当前|现在|现行|當前|現在|現行|最新")
_TRANSLATE = str.maketrans(
    "為於費價裏裡麼時間體稱義積數萬發幾現該適對開設舉長屬類與誰學國標準後臺館僅蓋樹數別個機構樣機參數歸權簡處組覆",
    "为于费价里里么时间体称义积数万发几现该适对开设举长属类与谁学国标准后台馆仅盖树数别个机构样机参数归权简处组覆",
)
_ATTRS = {
    "price": "月费|押金|定金|订金|保证金|运费|学费|年费|票价|售价|价格|费用|退款|租金|免运费",
    "parameter": "功率|容量|重量|人口|长度|高度|面积|时长|数量|速度|覆盖率|距离|森林覆盖率|气温|温度",
    "service": "服务|提供",
    "guarantee": "保证|承诺",
}
_ATTR = {a: k for k, v in _ATTRS.items() for a in v.split("|")}
_FIELD = "|".join(sorted(_ATTR, key=len, reverse=True))
_DATES = re.compile(r"\d{4}年(?:\d{1,2}月(?:\d{1,2}日)?)?")
_EVENT = "成立|始建|建成|建立|设立|出生|举行|召开|开幕|发射升空|发布|去世|逝世|开始|建"
_PLACE = "哪里|何地|何处|哪儿|什么地方"
_WHEN = "何时|什么时候|哪一年|哪年|何年|几几年|哪一天"
_FULL = "FULLY_SUPPORTED"
_REVIEW = "REVIEW_REQUIRED"


def _norm(s):
    return (
        re.sub(r"\s+", "", s or "")
        .translate(_TRANSLATE)
        .translate(
            str.maketrans(
                "種態筆關際區語擔務職館規則會門從業單車鐵導請經寫學術該",
                "种态笔关际区语担务职馆规则会门从业单车铁导请经写学术该",
            )
        )
        .replace("什麽", "什么")
        .replace("甚么", "什么")
    )


def _surface(raw):
    return _norm(raw).strip("。！？!?")


def _additional(raw):
    """Return only complete literal alternatives absent from the older parser."""
    text = _surface(raw)
    for clause in re.split("[，；]", text):
        m = re.fullmatch(rf"(.{{1,40}}?)(?:的)?({_FIELD})(?:为|是|:|：)?(.*)", clause)
        if m and (m[3] or m[2] == "免运费"):
            yield m[1], _ATTR[m[2]], m[2], m[3] or m[2]
        elif m := re.fullmatch(r"(.{1,32}?)(\d+(?:\.\d+)?元)", clause):
            yield m[1], "price", "价格", m[2]


def _observations(source, document_id, version, frozen):
    statements = list(_SENT.finditer(source))
    indices = {m.span(): i for i, m in enumerate(statements)}
    grants = [] if frozen else spans(source)
    graph = build(source, document_id, authorized_spans=grants)
    rows = graph["facts"]
    used = {
        (
            tuple(f["source_span"]),
            _norm(f["subject"]),
            _norm(f["verb"]),
            _norm(f["object"]),
        )
        for f in rows
    }

    def add(span, subject, predicate, verb, obj):
        text = source[slice(*span)]
        quantities = re.findall(
            r"(\d+(?:\.\d+)?)(%|％|元|千瓦|[kK]?W|瓦|公斤|千克|平方公里|公里|米|天|年|小时)",
            text,
        )
        row = {
            "fact_id": f"{version[:12]}:{span[0]}:extra{len(rows)}",
            "subject": subject,
            "predicate": predicate,
            "verb": verb,
            "object": obj,
            "text": text,
            "source_span": span,
            "supports": [span],
            "authorization": span in grants,
            "value": [x[0] for x in quantities],
            "unit": [x[1] for x in quantities],
            "time": _DATES.findall(text),
            "issues": [],
            "extraction_method": "literal_observation",
        }
        rows.append(row)
        return row

    for m in statements:
        if not m.group().strip() or m.group().lstrip().startswith("|"):
            continue
        for s, p, v, o in _additional(m.group()):
            if (m.span(), s, v, o) not in used:
                add(m.span(), s, p, v, o)
    contexts = {}

    def context(span, role):
        if span not in contexts:
            contexts[span] = add(span, None, role, role, source[slice(*span)])
        return contexts[span]

    for m in statements:
        if _REVOKED.search(m.group()) or _SCOPE.search(m.group()):
            context(
                m.span(), "revocation" if _REVOKED.search(m.group()) else "qualifier"
            )
    heading = None
    for m in statements:
        line = m.group().strip()
        if match := re.fullmatch(r"#{1,6}\s+([\w·]{2,30})", line):
            heading = (match[1], m.span())
            context(m.span(), "heading")
        elif heading and (bullet := re.fullmatch(r"(?:[-*+]|\d+[.)、])\s*(.+)", line)):
            for name, pred, verb, obj in _additional(heading[0] + bullet[1]):
                if name == _norm(heading[0]):
                    extra = add(m.span(), name, pred, verb, obj)
                    extra["supports"] = [heading[1], m.span()]
                    extra["extraction_method"] = "heading_list"
        else:
            heading = None
    # The same spans may have independent roles, e.g. a note and its predicate.
    for f in list(rows):
        for support in f["supports"]:
            if support != f["source_span"]:
                context(
                    tuple(support),
                    "header" if support[0] < f["source_span"][0] else "note",
                )
    facts = []
    for f in rows:
        a, b = f["source_span"]
        text = source[a:b]
        subject = _norm(f.get("subject"))
        if not subject and "IMPLICIT_SUBJECT" in f.get("issues", []):
            pronoun = re.match(
                r"^(?:[该此](?:馆|店|套餐|机型|服务|产品|机构|公司)|前者|后者|它|他|她)(?="
                + re.escape(_norm(f["verb"]))
                + ")",
                _surface(text),
            )
            if pronoun:
                subject = pronoun[0]
        subject = _CURRENT.sub("", _HISTORY.sub("", subject)).removesuffix("的")
        subject = re.sub(r"^(?:根据|根據|据|據)[^，：:]+[，：:]", "", subject)
        pred = f["predicate"]
        verb = _norm(f["verb"])
        obj = _norm(f["object"])
        if pred == "cause" and (
            verb in ("导致", "導致", "造成", "引发", "引發", "促使")
            or text.startswith(("因为", "因為", "由于", "由於"))
        ):
            subject, obj = obj, subject
        if verb in ("生于", "出生于"):
            verb = "出生"
        elif pred == "time":
            verb = verb.removesuffix("于")
        support = [tuple(v) for v in f["supports"]]
        deps = [contexts[v]["fact_id"] for v in support if v != (a, b)]
        conditions = list(f.get("condition", []))
        if _SCOPE.search(text) and not conditions:
            conditions = [text]
        times = f.get("time", [])
        record = {
            "fact_id": f["fact_id"],
            "document_id": document_id,
            "document_version": version,
            "block_id": f"block:{len(re.findall(r'\n+', source[:a]))}",
            "sentence_id": f"sentence:{indices.get((a, b), a)}",
            "source_span": [a, b],
            "source_hash": fingerprint(text),
            "subject": f.get("subject"),
            "canonical_subject": subject or None,
            "predicate": pred,
            "verb": verb,
            "object": f["object"],
            "canonical_object": obj,
            "value": f.get("value", []),
            "unit": f.get("unit", []),
            "polarity": f.get("polarity", "affirmed"),
            "modality": f.get("modality", ["asserted"]),
            "quantifier": re.findall(
                "所有|全部|部分|每个|每個|至少|最多|少数|大多数", text
            ),
            "temporal_scope": times,
            "geographic_scope": f.get("location", []),
            "population_scope": f.get("scope", [])
            or re.findall(r"(?:仅限|僅限|面向|适用于|適用於)([^，。；]+)", text),
            "conditions": conditions,
            "exceptions": [c for c in conditions if re.search("除|例外", c)],
            "attribution": f.get("attribution"),
            "evidence_ids": [f["fact_id"], *deps],
            "authorization_status": "AUTHORIZED_SOURCE"
            if f.get("authorization")
            else "UNAUTHORIZED_SOURCE",
            "valid_from": times[0] if times and re.search("自|起", text) else None,
            "valid_until": times[-1]
            if times and re.search("截至|截止|有效期至", text)
            else None,
            "revision_status": "withdrawn_or_revised"
            if _REVOKED.search(text)
            else "historical"
            if _HISTORY.search(text)
            else f.get("review_state", "review"),
            "dependent_fact_ids": deps,
            "possible_antecedents": f.get("coreference_candidates", []),
            "extraction_method": f.get("extraction_method", "bt3-rule"),
            "confidence": f.get("confidence", "observation"),
            "verification_status": f.get("verification_status", "review"),
            "text": text,
            "issues": list(f.get("issues", [])),
            "supports": [list(x) for x in support],
        }
        facts.append(record)
    _resolve(facts)
    _link(facts)
    return facts, grants


def _resolve(facts):
    """Only a unique literal alias or unambiguous preceding subject can supply an owner."""
    aliases = {}
    seen = {}
    for f in sorted(facts, key=lambda x: x["source_span"]):
        subject = f["canonical_subject"]
        if not subject:
            continue
        if (
            f["predicate"] == "alias"
            and f["verb"] in ("笔名", "简称", "别名", "又称", "又称为", "也称为")
            and re.fullmatch(r"[\w·]{2,30}", f["canonical_object"])
        ):
            aliases.setdefault(f["canonical_object"], []).append(f)
        pronoun = re.fullmatch(
            r"(?:该|此)(馆|店|套餐|机型|服务|产品|机构|公司)|前者|后者|它|他|她",
            subject,
        )
        if not pronoun:
            if (
                "COMPLEX_OWNER" not in f["issues"]
                and "IMPLICIT_SUBJECT" not in f["issues"]
                and f["predicate"] not in ("qualifier", "revocation")
            ):
                seen[subject] = f
            continue
        names = [n for n in seen if not pronoun[1] or n.endswith(pronoun[1])]
        if subject in ("前者", "后者"):
            names = [names[int(subject == "后者")]] if len(names) == 2 else []
        if len(names) != 1:
            f["issues"].append("AMBIGUOUS_ANTECEDENT")
            continue
        prev = seen[names[0]]
        f["canonical_subject"] = names[0]
        f["extraction_method"] = "unique_antecedent"
        f["dependent_fact_ids"].append(prev["fact_id"])
        f["evidence_ids"].append(prev["fact_id"])
        f["supports"].append(prev["source_span"])
    for f in facts:
        name = f["canonical_subject"]
        matches = aliases.get(name, [])
        if not matches or f["predicate"] == "alias":
            continue
        owners = {a["canonical_subject"] for a in matches}
        if len(owners) != 1:
            f["issues"].append("AMBIGUOUS_ANTECEDENT")
            continue
        a = matches[0]
        f["alias_owner"] = a["canonical_subject"]
        f["alias_evidence"] = {"fact_id": a["fact_id"], "source_span": a["source_span"]}


def _link(facts):
    claims = [
        f
        for f in facts
        if f["canonical_subject"]
        and not re.match(
            r"^(?:但|其|该|此|前者|后者|上述|它|他|她|表注|注：)",
            f["canonical_subject"],
        )
    ]
    for context in facts:
        if context["predicate"] not in ("qualifier", "revocation"):
            continue
        text = _surface(context["text"])
        if text.startswith(("表注", "备注", "注：", "注:")):
            continue
        position = context["source_span"][0]
        earlier = [f for f in claims if f["source_span"][0] < position]
        if not earlier:
            continue
        names = {f["canonical_subject"] for f in earlier}
        explicit = {
            name
            for name in names
            if re.match(r"^(?:但|不过|其中|关于)?" + re.escape(name), text)
        }
        if context["predicate"] == "revocation" and not re.search(
            "发射|成立|建立|出生|召开|开幕|举行|日期|年份|时间|更正|勘误|撤回", text
        ):
            # Withdrawal of a later benefit does not reverse an earlier dated event.
            earlier = [f for f in earlier if f["predicate"] != "time"]
        if explicit:
            earlier = [f for f in earlier if f["canonical_subject"] in explicit]
        elif re.search("该优惠|此优惠|上述优惠", text):
            earlier = [
                f
                for f in earlier
                if re.search("免运费|免運費|优惠|優惠|打折|减免|折扣", f["text"])
            ]
        elif re.search(r"(?:该|此)(馆|店|套餐|机型|服务|产品|机构)", text):
            kind = re.search(r"(?:该|此)(馆|店|套餐|机型|服务|产品|机构)", text)[1]
            earlier = [f for f in earlier if f["canonical_subject"].endswith(kind)]
        elif not re.match(
            r"^(?:但|该|此|其|上述|他|她|它|前者|后者|只有|仅限|例外|除|价格|目前|现|已|有效期|截止|截至|另)",
            text,
        ) and not _REVOKED.search(text):
            continue
        names = list(dict.fromkeys(f["canonical_subject"] for f in earlier))
        if text.startswith(("前者", "后者")) and len(names) == 2:
            earlier = [
                f
                for f in earlier
                if f["canonical_subject"] == names[int(text.startswith("后者"))]
            ]
        ambiguous = len({f["canonical_subject"] for f in earlier}) > 1
        for f in earlier:
            if context["fact_id"] in f["evidence_ids"]:
                continue
            f["dependent_fact_ids"].append(context["fact_id"])
            f["evidence_ids"].append(context["fact_id"])
            f["supports"].append(context["source_span"])
            if ambiguous:
                f["issues"].append("AMBIGUOUS_ANTECEDENT")
            elif context["predicate"] == "revocation":
                f["issues"].append("LATER_REVISION")
            else:
                f["conditions"].append(context["text"])
                if re.search("除外|例外|不含", text):
                    f["exceptions"].append(context["text"])


def _request(text, prior=""):
    """Closed, whole-clause question patterns prevent an unmatched suffix being ignored."""
    current = bool(_CURRENT.search(text))
    q = _CURRENT.sub("", text)
    result = {
        "text": text,
        "subject": None,
        "intent": "unknown",
        "attribute": None,
        "direction": "forward",
        "expected_answer_type": "unknown",
        "current": current,
    }

    def known(name, intent, attr=None, answer=None, **extra):
        name = name.removesuffix("的").removesuffix("之") or prior
        result.update(
            subject=name or None,
            intent=intent,
            attribute=attr or intent,
            expected_answer_type=answer or intent,
            **extra,
        )
        return result

    if m := re.fullmatch(
        rf"多少(平方公里|元|瓦|人|公里|千米|米)为(.+?)的({_FIELD})", q
    ):
        return known(m[2], _ATTR[m[3]], m[3], unit=m[1])
    if m := re.fullmatch(r"什么是(.+?)(?:的|之)定义", q):
        return known(m[1], "definition")
    if m := re.fullmatch(
        r"(.*?)(?:的)?(简称|别名|全称|笔名|原名|又称)(?:是|为)?(?:什么|谁|哪些)", q
    ):
        return known(m[1], "alias", m[2])
    if m := re.fullmatch(r"(.*?)(?:的)?(?:流程|步骤)(?:是|为)?(?:什么|哪些)", q):
        return known(m[1], "procedure")
    if m := re.fullmatch(
        r"(.*?)(?:的)?(?:条件|适用条件|前提)(?:是|为|有)?(?:哪些|什么)", q
    ):
        return known(m[1], "condition")
    if m := re.fullmatch(
        rf"(.*?)(?:的)?({_FIELD})(?:是|为|有|要|需要|要交|大约为)?(?:多少|几多|多少钱|多少元|多大|多高|多重|多少瓦|是多少|是什么|如何|吗|么)?",
        q,
    ):
        return known(m[1], _ATTR[m[2]], m[2])
    if m := re.fullmatch(r"(.*?)(?:的)?(?:要|卖|值)?多少钱", q):
        return known(m[1], "price", "价格")
    if m := re.fullmatch(r"(.*?)(?:是否|能否)(免运费|保证|承诺)(.*)", q):
        result["requirement"] = m[3]
        return known(m[1], _ATTR[m[2]], m[2], "boolean")
    if m := re.fullmatch(r"(.*?)(?:的)?退款(?:规则|条件|政策|流程)(?:是什么|如何)?", q):
        return known(m[1], "price", "退款")
    if m := re.fullmatch(
        r"(.*?)(?:适合|适用于|面向|仅限)(?:哪些人|谁|什么人|什么人群|哪类人|哪些群体)",
        q,
    ):
        return known(m[1], "audience")
    if m := re.fullmatch(
        r"(.*?)(?:的)?(?:目标人群|适用人群|服务对象)(?:是|为)?(?:哪些人|谁|什么人|什么人群|哪类人|哪些群体|什么)?",
        q,
    ):
        return known(m[1], "audience")
    if m := re.fullmatch(r"(.*?)(?:的)?(?:原因|起因)(?:是|为)?(?:什么|何|哪些)?", q):
        return known(m[1], "cause")
    if m := re.fullmatch(r"为什么(.+)", q):
        return known(m[1], "cause")
    if m := re.fullmatch(r"(.*?)为什么(.+)", q):
        return known(m[1] + m[2], "cause")
    if m := re.fullmatch(
        rf"(.*?)(?:是)?(?:在|于)?({_WHEN})(?:正式)?({_EVENT})(?:的)?", q
    ):
        return known(m[1], "time", m[3])
    if m := re.fullmatch(rf"(.*?)({_EVENT})(?:于|在|时间是|时间为|时间)?({_WHEN})", q):
        return known(m[1], "time", m[2])
    if m := re.fullmatch(rf"(.*?)(?:出生于|生于|出生在)({_PLACE})", q):
        return known(m[1], "location", "出生")
    if m := re.fullmatch(
        rf"(.*?)(?:位于|坐落于|坐落在|地处|设在|在|的位置是|的位置在)({_PLACE})", q
    ):
        return known(m[1], "location")
    if m := re.fullmatch(
        r"(哪(?:一)?(?:家|个|座|所)?)(馆|博物馆|图书馆|学校|公司|机构|城市|组织)?位于(.+)",
        q,
    ):
        return known(
            m[3], "location", answer="subject", direction="reverse", entity_type=m[2]
        )
    if m := re.fullmatch(r"(.+?)位于(.+?)(?:吗|么)", q):
        return known(m[1], "location", answer="boolean", premise=m[2])
    if m := re.fullmatch(r"(.*?)(?:是|指)(?:什么|何物|什么意思|什么东西)", q):
        return known(m[1], "definition")
    if m := re.fullmatch(r"(.*?)(?:的|之)?定义(?:是什么|为何|为)?", q):
        return known(m[1], "definition")
    if m := re.fullmatch(r"什么是(.+)", q):
        return known(m[1], "definition")
    if m := re.fullmatch(
        r"(.+?)是(?:什么|哪种|哪一种)(的一种(?:型态|型態|形式|模式|类型))", q
    ):
        return known(m[1], "definition", suffix=m[2])
    if m := re.fullmatch(r"(.+?)是一个怎样的(.+)", q):
        return known(m[1], "definition", suffix=m[2])
    if m := re.fullmatch(
        r"(.+?)(?:的)?(简称|别名|全称|笔名|原名|又称)(?:是|为)?(?:什么|谁|哪些)", q
    ):
        return known(m[1], "alias", m[2])
    if m := re.fullmatch(
        r"(.+?)(?:的)?(?:成员|组成部分|组成|构成|包含|包括)(?:是|为|有)?(?:什么|哪些|哪些部分)",
        q,
    ):
        return known(m[1], "part")
    if m := re.fullmatch(r"(.+?)(?:的)?(?:流程|步骤)(?:是|为)?(?:什么|哪些)", q):
        return known(m[1], "procedure")
    if m := re.fullmatch(r"(.+?)(?:担任|出任|担任了)(?:什么|哪些)(?:职位|职务)", q):
        return known(m[1], "identity")
    if m := re.fullmatch(
        r"(.+?)(?:提供|开设)(?:了)?(?:哪些|什么)(?:服务|项目|课程)", q
    ):
        return known(m[1], "service")
    if m := re.fullmatch(
        r"(.+?)(?:的)?(?:条件|适用条件|前提)(?:是|为|有)?(?:哪些|什么)", q
    ):
        return known(m[1], "condition")
    if m := re.fullmatch(
        r"(.+?)(?:和|与|及)(.+?)(?:的)?(?:差异|区别|不同)(?:是|为|有)?(?:什么|哪些)", q
    ):
        return known(m[1], "comparison", comparison=m[2])
    return result


def _query(question):
    q = re.sub("^(?:请问|我想知道|請問|想了解)", "", _surface(question))
    parts = []
    prior = ""
    for item in re.split(r"[，,、；;？?！!。]|以及|并且|同时|另外", q):
        if not item:
            continue
        # Split coordinated attributes without turning entity pairs into alternatives.
        pieces = re.split(rf"(?<=[费金率量积度])(?:和|与|及)(?=(?:{_FIELD}))", item)
        for piece in pieces:
            req = _request(piece, prior)
            if req["subject"]:
                prior = req["subject"]
            subjects = re.split(r"(?<!共)和|与|及", req["subject"] or "")
            if len(subjects) > 1:
                parts.extend([{**req, "subject": s or None} for s in subjects])
            else:
                parts.append(req)
    if not parts:
        parts = [_request("")]
    names = list(dict.fromkeys(p["subject"] for p in parts if p["subject"]))
    intents = list(dict.fromkeys(p["intent"] for p in parts))
    return {
        "original_question": question,
        "primary_intent": intents[0],
        "intents": intents,
        "subjects": names,
        "subject": names[0] if names else None,
        "requested_attributes": [p["attribute"] for p in parts],
        "time_requirement": _DATES.findall(q)
        + _CURRENT.findall(q)
        + _HISTORY.findall(q),
        "geographic_scope": re.findall(r"在([^\s，。]{1,12}(?:市|省|县|区|国))", q),
        "population_scope": re.findall(r"(?:针对|面向|仅限)([^，。]{1,15})", q),
        "premises": [p["premise"] for p in parts if p.get("premise")],
        "comparison_objects": [
            n
            for p in parts
            if p.get("comparison")
            for n in [p["subject"], p["comparison"]]
        ],
        "expected_answer_type": [p["expected_answer_type"] for p in parts],
        "required_facts": parts,
        "optional_facts": [],
        "mandatory_qualifiers": [],
        "false_premise": False,
        "multi_intent": len(parts) > 1,
        "subquestions": [p["text"] for p in parts],
    }


def _matches(f, r):
    if not r["subject"] or r["intent"] == "unknown":
        return False
    subject = f["canonical_subject"]
    if not subject or f["predicate"] != r["intent"]:
        return False
    if r["direction"] == "reverse":
        if f["canonical_object"] != r["subject"] or not subject.endswith(
            r.get("entity_type") or ""
        ):
            return False
    elif subject != r["subject"] and f.get("alias_owner") != r["subject"]:
        return False
    if (
        r["intent"] in ("parameter", "time", "price", "alias", "guarantee")
        and f["verb"] != r["attribute"]
    ):
        return False
    if r["intent"] == "location":
        if r["attribute"] == "出生":
            return f["verb"] == "出生"
        if f["verb"] not in ("位于", "坐落于", "坐落在", "设在", "地处"):
            return False
    if r.get("unit") and r["unit"] not in f["canonical_object"]:
        return False
    if r.get("requirement") and r["requirement"] != f["canonical_object"]:
        return False
    if r.get("suffix") and not f["canonical_object"].endswith(r["suffix"]):
        return False
    return not (r.get("comparison") and r["comparison"] != f["canonical_object"])


def _unsafe(f, r, source):
    text = f["text"]
    if any(
        i in f["issues"]
        for i in ("INVALID_DATE", "AMBIGUOUS_ANTECEDENT", "LATER_REVISION")
    ):
        return True
    if (
        f["polarity"] != "affirmed"
        or _UNCERTAIN.search(text)
        or _REVOKED.search(text)
        or _HISTORY.search(text)
    ):
        return True
    if set(f["modality"]) & {
        "historical",
        "planned",
        "suggested",
        "possible",
        "forecast",
        "prohibited",
    }:
        return True
    if (
        f["predicate"] in ("price", "parameter")
        and f["verb"] not in ("免运费", "退款")
        and not re.search(r"\d|[零一二三四五六七八九十百千万]", f["canonical_object"])
    ):
        return True
    if r["current"] and (not _CURRENT.search(text) or _DATES.search(text)):
        return True
    if re.match(r"^(其|该|此|这些|它|他们|他|她|上述|前者|后者)", r["subject"]):
        return True
    if f["predicate"] == "location" and re.match(
        r"^(?:\d{4}年|未知|不详|不明|待定)", f["canonical_object"]
    ):
        return True
    if f["canonical_object"] in (
        "未知",
        "不详",
        "不明",
        "待定",
        "暂无",
        "无",
        "-",
        "—",
    ):
        return True
    if (
        f["extraction_method"] != "unique_antecedent"
        and "IMPLICIT_SUBJECT" in f["issues"]
        and r["subject"] not in _surface(text).split("，")[0]
    ):
        return True
    return any(
        _REVOKED.search(source[a:b]) or _UNCERTAIN.search(source[a:b])
        for a, b in f["supports"]
    )


def _proof(groups):
    """Each subquery needs a complete alternative, including all of its dependencies."""
    alternatives = [[frozenset(map(tuple, f["supports"])) for f in fs] for fs in groups]

    def missing(available):
        return [
            i
            for i, choices in enumerate(alternatives)
            if not any(c <= available for c in choices)
        ]

    current = set().union(*(s for choices in alternatives for s in choices))
    for span in sorted(current, reverse=True):
        if not missing(current - {span}):
            current.remove(span)
    checks = []
    for span in sorted(current):
        lost = missing(current - {span})
        checks.append(
            {
                "span": list(span),
                "necessary": bool(lost),
                "still_supported": not lost,
                "missing_subquestions": lost,
            }
        )
    selected = [
        next(f for f in fs if set(map(tuple, f["supports"])) <= current)
        for fs in groups
    ]
    return selected, checks


def _binding(source, question, facts, frozen):
    query = _query(question)
    groups = []
    outcomes = []
    for req in query["required_facts"]:
        fs = []
        for f in facts:
            if not _matches(f, req):
                continue
            if (
                req["direction"] == "forward"
                and req["subject"] != f["canonical_subject"]
            ):
                alias = f["alias_evidence"]
                f = {
                    **f,
                    "supports": [*f["supports"], alias["source_span"]],
                    "evidence_ids": [*f["evidence_ids"], alias["fact_id"]],
                }
            fs.append(f)
        groups.append(fs)
        values = {
            f["canonical_subject"]
            if req["direction"] == "reverse"
            else f["canonical_object"]
            for f in fs
        }
        if req["intent"] == "unknown":
            status, reason = (
                ("OUT_OF_SCOPE", "UNSUPPORTED_REQUEST")
                if re.match("请生成|帮我写|写一篇|计算|翻译", req["text"])
                else ("INSUFFICIENT_EVIDENCE", "UNPARSED_RELATION")
            )
        elif not req["subject"]:
            status, reason = "AMBIGUOUS", "MISSING_SUBJECT"
        elif not fs:
            has_subject = any(f["canonical_subject"] == req["subject"] for f in facts)
            status, reason = (
                "INSUFFICIENT_EVIDENCE",
                "ATTRIBUTE_MISMATCH" if has_subject else "SUBJECT_MISMATCH",
            )
        elif any("AMBIGUOUS_ANTECEDENT" in f["issues"] for f in fs):
            status, reason = "AMBIGUOUS", "AMBIGUOUS_ANTECEDENT"
        elif len(values) > 1:
            status, reason = (
                ("AMBIGUOUS", "MULTIPLE_SUBJECTS")
                if req["direction"] == "reverse"
                else ("CONFLICTING_EVIDENCE", "MULTIPLE_VALUES")
            )
        elif any(_unsafe(f, req, source) for f in fs):
            status, reason = _REVIEW, "QUALIFIED_OR_REVISED_CLAIM"
        elif req.get("premise") and req["premise"] not in values:
            status, reason = "FALSE_PREMISE", "PREMISE_MISMATCH"
        else:
            status, reason = _FULL, "MINIMAL_SOURCE_RELATION"
        outcomes.append(
            {
                "status": status,
                "reason": reason,
                "evidence_ids": list(
                    dict.fromkeys(i for f in fs for i in f["evidence_ids"])
                ),
            }
        )
    priority = [
        "CONFLICTING_EVIDENCE",
        "FALSE_PREMISE",
        "AMBIGUOUS",
        _REVIEW,
        "INSUFFICIENT_EVIDENCE",
        "OUT_OF_SCOPE",
        _FULL,
    ]
    status = min((r["status"] for r in outcomes), key=priority.index)
    reason = next(r["reason"] for r in outcomes if r["status"] == status)
    query["false_premise"] = any(r["status"] == "FALSE_PREMISE" for r in outcomes)
    if status in ("OUT_OF_SCOPE", "INSUFFICIENT_EVIDENCE") and any(
        r["status"] == _FULL for r in outcomes
    ):
        status, reason = "PARTIALLY_SUPPORTED", "MISSING_SUBQUESTION"
    if frozen:
        status, reason = _REVIEW, "FROZEN_DATA"
    checks = []
    if status == _FULL:
        selected, checks = _proof(groups)
    else:
        selected = [f for fs in groups for f in fs]
    evidence = sorted({tuple(v) for f in selected for v in f["supports"]})
    evidence = [list(x) for x in evidence]
    ids = list(dict.fromkeys(i for f in selected for i in f["evidence_ids"]))
    query["mandatory_qualifiers"] = list(
        dict.fromkeys(c for f in selected for c in f["conditions"])
    )
    return {
        "question": question,
        "query": query,
        "status": status,
        "spans": evidence,
        "minimal_evidence": evidence if status == _FULL else [],
        "evidence_ids": ids,
        "reason": reason,
        "intent": query["intents"],
        "subjects": query["subjects"],
        "constraints": query["mandatory_qualifiers"],
        "complete_proof": status == _FULL
        and bool(checks)
        and all(c["necessary"] for c in checks),
        "context_dependency": len(evidence) > 1 or bool(query["mandatory_qualifiers"]),
        "removal_checks": checks,
        "subquestion_results": outcomes,
    }


def analyze(
    source: str,
    questions: list[str] | tuple[str, ...],
    *,
    article_id="preview",
    frozen=(),
    as_of=None,
) -> dict[str, Any]:
    if not isinstance(source, str) or not source.strip():
        raise ValueError("source")
    if (
        not isinstance(questions, (list, tuple))
        or not 1 <= len(questions) <= 12
        or any(not isinstance(q, str) or not q.strip() for q in questions)
    ):
        raise ValueError("questions")
    version = fingerprint(source)
    facts, grants = _observations(source, article_id, version, frozen)
    return {
        "version": VERSION,
        "source_id": article_id,
        "document_version": version,
        "as_of": str(as_of or date.today().isoformat()),
        "facts": facts,
        "bindings": [_binding(source, q, facts, bool(frozen)) for q in questions],
        "authorized_spans": [list(x) for x in grants],
        "sealed": bool(frozen),
        "model_claims_authorized": False,
    }


def verify_edit(source: str, candidate: str, *, question=None, mode="rewrite"):
    """Only byte-identical preservation or a proven closed extract may pass."""
    if not isinstance(source, str) or not isinstance(candidate, str):
        raise TypeError("text")
    if mode not in {"rewrite", "extract", "table", "summary"}:
        raise ValueError("mode")
    hard = []
    review = []
    if not source.strip():
        hard.append("EMPTY_SOURCE")
    if not candidate.strip():
        hard.append("EMPTY_CANDIDATE")
    proof = None
    if question and source.strip():
        proof = analyze(source, [question])["bindings"][0]
        if proof["reason"] in (
            "SUBJECT_MISMATCH",
            "ATTRIBUTE_MISMATCH",
            "PREMISE_MISMATCH",
        ):
            hard.append(proof["reason"])
        elif proof["status"] != _FULL:
            review.append("QUESTION_NOT_SUPPORTED")
        elif any(source[a:b] not in candidate for a, b in proof["minimal_evidence"]):
            hard.append("MISSING_ANSWER_EVIDENCE")
    if source != candidate:
        source_sent = [
            m.group().strip() for m in _SENT.finditer(source) if m.group().strip()
        ]
        cand_sent = [
            m.group().strip() for m in _SENT.finditer(candidate) if m.group().strip()
        ]
        closed = bool(
            proof
            and proof["complete_proof"]
            and mode == "extract"
            and cand_sent == [source[a:b].strip() for a, b in proof["minimal_evidence"]]
        )
        if not closed:
            if any(
                (
                    _SCOPE.search(s)
                    or _REVOKED.search(s)
                    or _HISTORY.search(s)
                    or _UNCERTAIN.search(s)
                )
                and s not in candidate
                for s in source_sent
            ):
                hard.append(
                    "TABLE_CONDITION_OMITTED"
                    if mode == "table"
                    else "CONDITION_OR_POLARITY_LOST"
                )
            if mode != "extract" and (
                any(s not in cand_sent for s in source_sent)
                and all(s in source_sent for s in cand_sent)
                or any(
                    c not in candidate
                    for c in re.findall(
                        r"(?:^|[，；。])([^，。；\n]*?\d+(?:\.\d+)?(?:元|万元|瓦|W|%|％|人|台|米|天|年))",
                        source,
                    )
                )
                and mode != "table"
            ):
                hard.append("FACT_DELETED")
            review.append("UNPROVEN_REWRITE")
    return {
        "state": "HARD_BLOCK" if hard else _REVIEW if review else "AUTO_PASS",
        "reasons": list(dict.fromkeys(hard + review)),
        "source_hash": fingerprint(source),
        "candidate_hash": fingerprint(candidate),
        "mode": mode,
    }
