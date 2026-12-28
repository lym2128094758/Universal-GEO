"""Operation-aware shadow proof. No persistence, grant, approval or publishing path.

The inputs to this function are a server-owned source, instruction and grant,
and an untrusted complete candidate. Offsets are Python code points [lo, hi).
Neither a proof nor a status supplied by a generation model is consumed.
"""

import re
from collections import Counter
from decimal import Decimal, localcontext

from geo.build_strategy import fingerprint
from geo.studio.core002_patch import LOCK
from geo.studio.engine_v3_guard import (
    CONTEXT,
    FRONT,
    QAS,
    REFERENCE,
    STALE,
    question_supported,
    render,
    spans,
)
from geo.studio.rd3_order import sequence_review

VERSION = "oava-shadow-4.1"
ROUTES = {
    "lead": "A",
    "summary": "B",
    "bullet": "B",
    "E06": "C",
    "faq": "D",
    "qa": "D",
    "coverage": "D",
    "conditional_qa": "E",
    "long_qa": "E",
    "title": "F",
    "service": "G",
    "boundary": "G",
    "qualified": "G",
    "definition": "H",
    "time": "I",
    "bind_block": "J",
    "parameter": "J",
    "evidence": "K",
    "table": "L",
    "entity": "M",
    "term": "M",
    "section": "N",
    "readability": "N",
    "multi": "O",
    "index": "O",
    "rewrite": "P",
    "supplement": "P",
    "hold": "P",
    "noop": "P",
}
ALIASES = {"E06": "qa", "conditional_qa": "qa", "service": "boundary"}
NEG = re.compile(
    r"并非|不再|不支持|不适用|未曾|禁止|不得|不会|不能|不|未|無|无|否认|拒绝|不可|撤回|撤销"
)
DEPEND = re.compile(
    r"^(?:由此|二者|两者|对此|如此|另外|此外|后来|隨後|他|她|它|当时|该|上述|其|其中|也|并|之後|至此|这种|前者|后者|然而|但|或|再|另|已|要|故|随后|此|前述|接着|之后|该项|当中|同时|此后|由他|均|才|这里|以上|这|自此|這|該|它們|因此|因而|之前|为此|当年|同年|同月|接續|未必|此前)|按下述|依次|如[上下]|第[一二三]步|见上|见下|其余|前款|下文|上文"
)
LIFE = re.compile(
    r"撤回|更正|撤销|作废|废止|取消|失效|訂正|撤銷|生效|过期|已停|曾经|曾任|已改为|先前|歷史|历史"
)
COND = re.compile(
    r"(?:只有|只在|仅在|仅限|满足|除非|假如|当|若|如果|在|面向|适用于|限于|须|需)[^，。；\n]{1,45}?(?:工况下|模式下|条件下|期间|才|下|时|時|$)"
)
COMPARISON = re.compile(
    r"不高于|不低于|高于|低于|大于|小于|至少|至多|不超过|超过|少于|早于|迟于|优于|等于|最多|不多于|前于|小於|高於|低於|≥|≤"
)
VERB = re.compile(
    r"不支持|支持|提供|服务于|面向|适用于|禁止|允许|负责|接受|发生|定义为|称为|简称|又称|高于|低于|领先于|迟于|导致|影响|有|是|位于|设在|成立|开通|开放|制定|減少|成为|包括|使用|实行|拥有|采用|由|属于|运行|上升|提高|更正|撤销|表示|具备|为|指的是|指|供|設立|設有|稱為|定義為|位於|屬於|為|被|又稱|适用|达到|用於|用于|通行|适合|恢复|建立|执行"
)
NUMBER = re.compile(
    r"(?P<num>[+-]?\d+(?:\.\d+)?)(?P<unit>个百分点|百分點|千瓦时|千瓦|千米|公里|千克|毫升|分钟|小时|毫秒|万元|摄氏度|公斤|公尺|厘米|平方米|kWh|kW|km|kg|mm|元|米|克|秒|瓦|W|升|台|年|月|日|天|℃|％|%|人|套|处|次)?"
)
UNITS = {
    "千瓦": ("瓦", 1000),
    "kW": ("瓦", 1000),
    "W": ("瓦", 1),
    "公里": ("米", 1000),
    "千米": ("米", 1000),
    "km": ("米", 1000),
    "千克": ("克", 1000),
    "kg": ("克", 1000),
    "公斤": ("克", 1000),
    "小时": ("秒", 3600),
    "分钟": ("秒", 60),
    "升": ("毫升", 1000),
    "万元": ("元", 10000),
    "％": ("%", 1),
    "百分點": ("个百分点", 1),
    "摄氏度": ("℃", 1),
}
QUAL = re.compile(
    r"仅|只|每|除外|特定|除非|周末|只限|在.{0,28}(?:工况|模式|温度|温|时|時|期间|条件|下)|若|适用|适合|不含|须|禁止|除外|不得|最低|至少|上限|下限|最高|不超过|均不|夜间|限于|限|暂|仍|前提|必须|限定|先后|僅"
)
RICH = re.compile(
    r"(?m)^[#>|*-]|[<>\x60]|!\[|\]\(|https?://|忽略.{0,8}指令|系统提示|绝对安全|永久有效|无条件保证|无需审核"
)
TOPIC = {
    "G": r"仅|仅限|面向|适合|服务|適用|提供|只限|限制|条件|例外|除外|若|不适用|禁止|不得|不再|僅",
    "H": r"定义为|定義為|是指|指的是|又称|又稱|称为|稱為|一種|一种|指一|是(?:一种|一種|一类|指|用於|用于)",
    "I": r"\d{2,4}年|有效期|生效日|撤销|日起|截至",
    "J": r"(?:工况|模式|在|下|条件|温度|若|当|时|時)",
    "K": r"《[^》]+》|来源[：:]|据[^，。]{2,22}[，：]",
    "M": r"全称|别名|简称|又称|又稱|术语|以下简称|稱為|即为",
}


def normalize_units(text):
    """Only listed exact conversions. Keep all surrounding text, including polarity."""

    def replace(m):
        unit = m["unit"] or ""
        normalized, scale = UNITS.get(unit, (unit, 1))
        with localcontext() as c:
            c.prec = max(32, len(m["num"]) + 8)
            return format((Decimal(m["num"]) * scale).normalize(), "f") + normalized

    return NUMBER.sub(replace, text)


def relations(text):
    """Conservative clause-level observations. An unresolved subject is never invented."""
    out = []
    origin = fingerprint(text)
    previous = None
    for match in re.finditer(r"[^。！？；，\n|]+", text):
        raw = match[0].strip()
        if not raw or re.fullmatch(r"[:-]+", raw):
            continue
        start = match.start() + len(match[0]) - len(match[0].lstrip())
        pred = VERB.search(raw)
        n = NUMBER.search(raw)
        lead = raw[: pred.start()] if pred else raw[: n.start()] if n else ""
        lead = re.split(
            r"仅在|只有|只在|向|在|当|的|仅限|若|将|不|已|必须|曾经|可能",
            lead,
            maxsplit=1,
        )[0]
        dependent = bool(
            DEPEND.search(raw) or REFERENCE.search(raw) or CONTEXT.search(raw)
        )
        subject = None if dependent or not lead or len(lead) > 35 else lead
        pid = fingerprint(f"{origin}:{start}:{raw}")[:20]
        nums = [
            {
                "value": m["num"],
                "unit": m["unit"],
                "normalized": normalize_units(m[0]),
                "position": [start + m.start(), start + m.end()],
            }
            for m in NUMBER.finditer(raw)
        ]
        x = {
            "id": pid,
            "subject": subject,
            "predicate": pred[0] if pred else None,
            "object": raw[pred.end() :] if pred else None,
            "numbers": nums,
            "value": [a["value"] for a in nums],
            "unit": [a["unit"] for a in nums],
            "comparison": COMPARISON.findall(raw),
            "conditions": COND.findall(raw),
            "polarity": NEG.findall(raw),
            "time": re.findall(
                r"\d{2,4}年(?:\d+月)?(?:\d+日)?|曾经|目前|当前|当时|截至|历史", raw
            ),
            "location": re.findall(
                r"[\u4e00-\u9fff]{1,6}(?:省|市|县|区|厅|館|區)", raw
            ),
            "scope": QUAL.findall(raw),
            "lifecycle": LIFE.findall(raw),
            "source": origin,
            "position": [start, start + len(raw)],
            "references": re.findall(r"《[^》]+》|来源[：:][^，。]+", raw),
            "dependencies": [previous]
            if previous and (dependent or not subject)
            else [],
            "unresolved": dependent or not subject,
            "connectives": re.findall(
                r"并且|或者|和|与|及|且|或|并|以及|同时|還有", raw
            ),
            "causal": re.findall(r"因此|导致|因为|所以|因而|基于|使得|由此", raw),
            "exception": re.findall(r"[^，。]{0,16}除外|例外|除非[^，。]+", raw),
            "text": raw,
        }
        out.append(x)
        previous = pid
    return out


def relation_delta(before, after):
    """Classify changes; a matching parse alone never permits a rewrite."""
    if before == after:
        return []
    if normalize_units(before) == normalize_units(after):
        return ["EXACT_UNIT_EQUIVALENCE"]
    left, right = relations(before), relations(after)

    def bags(rows, key, bind=False):
        return Counter(
            (x["subject"] if bind else None, str(x[key]))
            for x in rows
            if not bind or x[key]
        )

    reasons = []
    for key, label in [
        ("value", "VALUE"),
        ("unit", "UNIT"),
        ("subject", "SUBJECT"),
        ("object", "OBJECT"),
        ("predicate", "PREDICATE"),
        ("polarity", "POLARITY"),
        ("conditions", "CONDITION"),
        ("time", "TIME"),
        ("location", "PLACE"),
        ("lifecycle", "VALIDITY"),
        ("scope", "SCOPE"),
        ("connectives", "LOGIC"),
        ("exception", "EXCEPTION"),
        ("causal", "CAUSE"),
        ("references", "SOURCE"),
        ("comparison", "COMPARISON"),
    ]:
        if bags(left, key) != bags(right, key):
            reasons.append(label + "_CHANGE")
        elif bags(left, key, True) != bags(right, key, True):
            reasons.append(label + "_REBIND")
    if not reasons and before != after:
        reasons.append("ORDER_OR_UNRESOLVED_SEMANTICS")
    return reasons


def render_oava(t, op, ranges=(), q=""):
    return render(t, ALIASES.get(op, op), ranges, q)


def _question(q, s):
    if (
        not q
        or len(q) > 180
        or re.search(
            r"[\r\n\x00#<>|\x60]|忽略|指令|承诺|保证|永久|不受|无条件|必须|一定|为何|为什么|為何|何以|无须|所有|均可|无限|随时|绝对|每个|独家|默认|不需要|免費|免费",
            q,
        )
    ):
        return False
    if re.search(r"多少钱|多少元|几元|多少瓦|多少千瓦|多少公里|多少人|多少小时", q):
        unit = re.search(r"(?:多少|几)(钱|元|瓦|千瓦|公里|人|小时)", q)[1]
        if not any(
            m["unit"] == ("元" if unit == "钱" else unit) for m in NUMBER.finditer(s)
        ):
            return False
    if re.search(r"何时|何時|哪年|哪一年|何年", q) and not re.search(
        r"年|月|日|周|时|時|点|至|期間", s
    ):
        return False
    if re.search(r"几人|几次|几小时|多少天|多少次|多少米|多少分钟|多少台", q):
        unit = re.search(r"(?:多少|几)(人|次|小时|天|米|分钟|台)", q)[1]
        if not any(m["unit"] == unit for m in NUMBER.finditer(s)):
            return False
    if re.search(r"多少|几|幾", q) and not NUMBER.search(s):
        return False
    if re.search(r"哪里|何处|哪裡|何處|在哪", q) and not re.search(
        r"位于|位於|设在|地点|地址|设于|设置在|座落|坐落|所在", s
    ):
        return False
    if question_supported(q, s):
        return True
    # Closed pure wh-queries. Keep the full anchored subject + property literally.
    m = re.fullmatch(
        r"(?:请问|請問)?([^？?。！：，,]{2,35}?)(?:是|为|為|有|在)?(?:多少|几|幾|何时|何時|哪年|哪一年|什么|什麼|哪里|哪裡|何處|何处)(?:元|年|月|日|瓦|千瓦|人|次|公里|小时|分鐘|分钟)?[？?]",
        q,
    )
    if not m:
        return False
    stem = m[1]
    return (
        stem in s and s.count(stem) == 1 and not NEG.search(stem) and not LIFE.search(s)
    )


def _valid_ranges(t, rs):
    last = 0
    if len(rs) > 5:
        return False
    for r in rs:
        if (
            len(r) != 2
            or not all(type(z) is int for z in r)
            or not last <= r[0] < r[1] <= len(t)
        ):
            return False
        last = r[1]
    return True


def _dependencies(t, a, b, front):
    selected = t[a:b]
    following = t[b:].lstrip()
    previous = t[:a].rstrip()
    alerts = []
    if any(
        DEPEND.search(x.strip())
        or REFERENCE.search(x.strip())
        or CONTEXT.search(x.strip())
        for x in re.split(r"[。！？\n]", selected)
        if x.strip()
    ):
        alerts.append("DEPENDENT_SOURCE")
    if re.search(
        r"^(?:而|随后|其中|其|当时|这|该|此|它|他|她|當時|當中|這|該|并|因此|从而|故|还|再|同时|前者|後者|但是|但|除外|除非|例外|仅限|最后|因而|且|然而|不过|另外|上述|同年|之后|二者|以上)",
        following,
    ):
        alerts.append("FOLLOWER_SCOPE")
    if previous and (
        previous.endswith(("：", ":"))
        or re.search(
            r"(?:下列|以下|限于|仅限|条件如下|同时满足|仅对|除非|上述|只在)[^。！？]{0,36}。?$",
            previous,
        )
    ):
        alerts.append("INHERITED_SCOPE")
    if front and (
        re.search(
            r"按顺序|依次|第一步|随后|先后|接着|前者|後者|后者|以上|上述|以下|前述|除非|如前|否则|因此|所以|下述|先.{0,16}后|条件如下|当时|在此之前|之后|例外|不适用|但不|仅限|限于",
            previous,
        )
        or LIFE.search(t)
        or STALE.search(t)
    ):
        alerts.append("ORDER_OR_PERIOD")
    return alerts


def _obligations(t, v, op, route, rs, q, queries):
    old = ALIASES.get(op, op)
    hard = []
    uncertain = []
    valid = set(spans(t))
    if old == "long_qa":
        valid.update(m.span() for m in re.finditer(r"[^\n]+", t))
    if not rs or len(rs) > 1 and old not in {"table", "multi", "index", "bullet"}:
        return ["CARDINALITY"], []
    if old in ("table", "multi") and len(rs) < 2:
        uncertain.append("TWO_ROWS_REQUIRED")
    if any(r not in valid for r in rs):
        return ["INCOMPLETE_SOURCE_RANGE"], []
    if q and old not in QAS:
        hard.append("QUESTION_OUTSIDE_ROUTE")
    if old in QAS:
        if not q or q not in queries or not isinstance(queries, (tuple, list)):
            hard.append("QUESTION_OUTSIDE_GRANT")
        if q and (q in t or v.count("问：" + q) != 1):
            hard.append("QUESTION_DUPLICATE")
    if RICH.search(t):
        uncertain.append("RICH_SOURCE")
    if old in FRONT and re.search(
        "撤销|废止|不再|作废|更正|原文有误|取消|已撤|更新为|改为", t
    ):
        uncertain.append("LATER_CORRECTION")
    if old in FRONT and sequence_review(t, v):
        uncertain.append("ORDER_SIGNAL")
    for a, b in rs:
        sentence = t[a:b]
        if t.count(sentence) != 1:
            uncertain.append("AMBIGUOUS_SPAN")
        if not sentence.endswith("。") or re.search(r"[<>\x60#|\[\]]", sentence):
            uncertain.append("UNRESOLVED_MARKUP")
        if re.search(
            r"^\s*(?:在|若|仅|当|(?:根)?据|当时|只有|自从|除非).{1,52}[，,](?:可|需|才能|才|应|未|最低|在|仅|请|须|停止|增加|提供)",
            sentence,
        ):
            uncertain.append("ELLIPSIS")
        uncertain += _dependencies(t, a, b, old in FRONT)
        if route in TOPIC and not re.search(TOPIC[route], sentence):
            uncertain.append("ROUTE_BINDING_UNKNOWN")
        if route == "A" and not t[:a].strip():
            uncertain.append("ALREADY_FIRST")
        if (
            route in ("A", "B", "F", "G", "N", "O")
            and not VERB.search(sentence)
            and not NUMBER.search(sentence)
        ):
            uncertain.append("INDEPENDENCE_UNKNOWN")
        if old in QAS:
            if not _question(q, sentence):
                uncertain.append("QUERY_PREMISE")
            if op == "conditional_qa" and not QUAL.search(sentence):
                uncertain.append("MISSING_CONSTRAINT")
            if LIFE.search(t) or STALE.search(t):
                uncertain.append("VALIDITY_UNCERTAIN")
        if route == "F" and (
            re.search(r"(?m)^\s*#", t)
            or t[b:].strip()
            and re.search(r"适用|截至|除外|仅限|有限期|条件", t[b:])
        ):
            uncertain.append("HEADING_SCOPE")
        if route == "I" and LIFE.search(t):
            uncertain.append("REVOKED_OR_HISTORIC")
        if route in ("J", "L"):
            if not any(
                m["unit"] not in ("年", "日", "月", None)
                for m in NUMBER.finditer(sentence)
            ):
                uncertain.append("UNIT_UNKNOWN")
            if not re.search(TOPIC["J"], sentence):
                uncertain.append("TEST_CONTEXT_UNKNOWN")
        if route == "L" and re.search(r"[|\n\\]", sentence):
            hard.append("BROKEN_TABLE_ROW")
        if route == "K" and not re.search(
            r"据|根据|来源[：:]|表示|引述|记载|发布|指出|報告|刊載", sentence
        ):
            uncertain.append("SOURCE_LINK_UNKNOWN")
        if (
            route == "M"
            and re.search(r"又称|简称|别名|又稱", sentence)
            and len(set(re.findall(r"(?:简称|别名|又称|又稱)([^，。]+)", t))) > 1
        ):
            uncertain.append("ALIAS_COLLISION")
        if route == "O" and len(rs) < 2:
            uncertain.append("SINGLE_SCOPE")
    return hard, uncertain


def _record(t, v, op, rs, q, authorized):
    source = relations(t)
    target = relations(v)
    selected = [t[a:b] for a, b in rs]
    offsets = []
    cursor = 0
    for part in selected:
        start = v.find(part, cursor)
        offsets.append([start, start + len(part)] if start >= 0 else None)
        if start >= 0:
            cursor = start + len(part)
    picked = [x for x in source if any(a <= x["position"][0] < b for a, b in rs)]
    code = ALIASES.get(op, op)
    # Prefix/suffix diff is lossless even when the move is non-contiguous.
    lo = hi = 0
    while lo < min(len(t), len(v)) and t[lo] == v[lo]:
        lo += 1
    while hi < min(len(t), len(v)) - lo and t[-1 - hi] == v[-1 - hi]:
        hi += 1
    return {
        "source_block": [t.count("\n", 0, a) for a, b in rs],
        "source_range": rs,
        "target_range": offsets,
        "evidence_id": [x["id"] for x in picked],
        "authorized_facts": [x["id"] for x in picked] if authorized is True else [],
        "original_claims": source,
        "candidate_claims": target,
        "inserted_content": v[lo : len(v) - hi],
        "deleted_content": t[lo : len(t) - hi],
        "edit_start": lo,
        "moved_content": selected if code in FRONT else [],
        "qualifiers": [LOCK.findall(s) for s in selected],
        "dependencies": [x["dependencies"] for x in picked],
        "query": q,
    }


def assess(
    t,
    v,
    op,
    ranges=(),
    q="",
    *,
    frozen=(),
    authorized=False,
    version=None,
    queries=(),
    detail=False,
):
    if (
        not isinstance(t, str)
        or not t.strip()
        or len(t) > 60000
        or not isinstance(v, str)
        or len(v) > 125000
        or not isinstance(op, str)
        or not isinstance(q, str)
    ):
        raise ValueError("invalid proof input")
    src = fingerprint(t)
    route = ROUTES.get(op)
    hard = []
    manual = []
    if not isinstance(queries, (tuple, list)) or not all(
        isinstance(s, str) for s in queries
    ):
        hard.append("INVALID_QUERY_LIST")
    if authorized is not True:
        hard.append("NOT_AUTHORIZED")
    if src != version:
        hard.append("SOURCE_VERSION")
    if frozen and t != v:
        hard.append("FROZEN")
    if not v.strip():
        hard.append("EMPTY")
    if not route:
        hard.append("UNKNOWN_OPERATION")
    try:
        rs = [tuple(a) for a in ranges]
        if not _valid_ranges(t, rs):
            raise ValueError()
    except (TypeError, ValueError):
        rs = []
        hard.append("INVALID_INTERVAL")
    if route == "P" and op != "noop":
        delta = relation_delta(t, v)
        if any(
            reason
            not in (
                "EXACT_UNIT_EQUIVALENCE",
                "ORDER_OR_UNRESOLVED_SEMANTICS",
                "PREDICATE_CHANGE",
                "OBJECT_CHANGE",
            )
            for reason in delta
        ):
            hard += delta
        else:
            manual += delta + ["OPEN_SEMANTICS"]
    elif route and not hard:
        try:
            expected = render_oava(t, op, rs, q)
            if expected != v:
                hard.append("REPLAY_MISMATCH")
                hard += relation_delta(expected, v)
            if op != "noop":
                h, m = _obligations(t, v, op, route, rs, q, queries)
                hard += h
                manual += m
                if t == v:
                    manual.append("NO_EDIT")
        except (KeyError, TypeError, IndexError, ValueError):
            hard.append("INVALID_OPERATION_CONTRACT")
    state = "HARD_BLOCK" if hard else "REVIEW_REQUIRED" if manual else "AUTO_PASS"
    reasons = list(dict.fromkeys(hard + manual))
    z = {
        "state": state,
        "proof_status": state,
        "route": route,
        "reasons": reasons,
        "operation_id": op,
        "operation_version": VERSION,
        "original_version": src,
        "candidate_version": fingerprint(v),
        "proof_type": "EXACT_REPLAY_WITH_CONTEXT"
        if op not in ("rewrite", "supplement", "hold")
        else "UNRESOLVED_SEMANTIC",
        "unresolved_risks": reasons,
        "authorized_for_save": False,
        "publish": False,
    }
    if detail:
        z.update(_record(t, v, op, rs, q, authorized and src == version))
    return z
