"""Closed, source-first QA. Reject ambiguous roles even if every character replays."""

import re

from geo.build_strategy import fingerprint
from geo.studio.engine_v3_guard import spans
from geo.studio.engine_v4_oava import COMPARISON, DEPEND, LIFE, NEG, relations
from geo.studio.engine_v4_scope import LIMIT, PAST

PRICE = r"价格|價格|售价|售價|票价|票價|费用|費用|月费|年费|押金|定金|租金|金额|金額"
DELTA = re.compile(
    "上涨|上漲|下调|调高|升至|降至|提高|涨价|降价|降低|增加|节省|涨了|折扣|补贴|优惠|減免|减免|另收|预付|抵扣|差价|另计|另付|立减|减去|含税|不含|附加|包含|另加|起售|折后|浮动|返还|退还|每月|每年|按月|按年|按次|区间|起步"
)
BOUND = re.compile(
    "仅|只有|限定|只限|僅|如果|除非|除外|适用|適用|特定|部分|老客户|新客|会员|會員|地区|地區|限时|限時|需要|满足|符合|同时|免费|另有|以.+为准|不同|分别|分別|另外|例外|以下|但|而非|至|每人|每次"
)
PERIOD = re.compile(
    r"20\d{2}年|\d+月\d+日|即将|尚未|将于|未来|原来|原先|往年|去年|历史|從前|当年|已废|已撤|生效|期满|到期|变动|調整|调整|终止|失效|修订|取消|停售|暂停|待定|暂定|旧版"
)
WORD = r"[\u3400-\u9fffA-Za-z0-9·]{2,30}"
ATTR = (
    PRICE
    + "|功率|时长|時間|长度|高度|名额|面积|人口|数量|人数|容量|重量|距离|速度|時長"
)
UNIT = "千瓦|分钟|小時|小时|公里|厘米|平方米|公尺|万元|天|元|人|台|米|瓦|年|次|秒|名|克|升|%"
EXACT = re.compile(
    rf"(?P<owner>{WORD}?)(?P<attr>{ATTR})(?:为|為|是|：|:)(?P<num>\d+(?:\.\d+)?)(?P<unit>{UNIT})。"
)
ASK = re.compile(
    rf"(?P<owner>{WORD}?)(?P<attr>{ATTR})(?:是|为|為)?(?:多少|几|幾)(?P<unit>{UNIT})?[?？]"
)
SCOPED = re.compile(r"在[^在，。]{1,14}(?:模式下|条件下|工况下)")


def relation(t, a, b, q):
    s = t[a:b]
    facts = relations(s)
    qm = ASK.fullmatch(q)
    fm = EXACT.fullmatch(s)
    d = {
        "source": fingerprint(t),
        "span": [a, b],
        "question": q,
        "query": qm.groupdict() if qm else {},
        "evidence": fm.groupdict() if fm else {},
        "facts": facts,
        "conditions": SCOPED.findall(s),
        "time": PERIOD.findall(s),
        "comparison": COMPARISON.findall(s),
        "negation": NEG.findall(s),
        "authorized_by": "server_scope_only",
    }

    def done(status, detail):
        return d | {"status": status, "reason": detail}

    if (
        (a, b) not in spans(t)
        or not s.endswith("。")
        or t.count(s) != 1
        or not q.endswith(("?", "？"))
    ):
        return done("UNANSWERABLE", "BOUNDARY_OR_VERSION")
    if DEPEND.search(s) or re.search(
        r"^(?:他|它|她|该|此|本项|这|其|上述|該|兩者|兩項)", q
    ):
        return done("UNKNOWN_SUBJECT", "COREFERENCE")
    if (
        NEG.search(s)
        or NEG.search(q)
        or re.search(
            "是否|是不是|为什么|为何|一定|保证|必然|永久|所有|总是|无需|免费|均可|每个|全部",
            q,
        )
    ):
        return done("FALSE_PREMISE", "NEGATION_OR_ASSUMPTION")
    event = re.fullmatch(
        rf"({WORD}?)(?:于|於)(\d{{4}}年)(成立|建成|开放|開放|设立|設立)。", s
    )
    if (
        event
        and q
        in {
            event[1] + z + event[3] + end
            for z in ("何时", "何時", "哪一年")
            for end in ("？", "?")
        }
        and t.count(event[1]) == 1
        and not LIFE.search(t)
    ):
        return done("SUPPORTED", "DATED_EVENT")
    if PAST.search(s) or LIFE.search(s) or PERIOD.search(s):
        return done("TIME_UNCLEAR", "NONCURRENT")
    if LIMIT.search(s) or COMPARISON.search(s) or DELTA.search(s):
        return done("CONFLICT", "DELTA_OR_BOUND")
    if BOUND.search(s):
        return done("PARTIAL", "SCOPE")
    if qm:
        if not fm:
            return done("UNANSWERABLE", "EXACT_PREDICATE_REQUIRED")
        if qm["owner"] != fm["owner"]:
            return done("UNKNOWN_SUBJECT", "OWNER")
        if qm["attr"] != fm["attr"] or (qm["unit"] and qm["unit"] != fm["unit"]):
            return done("CONFLICT", "ATTRIBUTE_OR_UNIT")
        owner = fm["owner"]
        if re.search(
            "与|與|及|和|或|以及|分别|分別|并|限|截至|每|从|已|将|后来|之后|方案中|是|比|向|免|仅|优惠|之差",
            owner,
        ):
            return done("UNKNOWN_SUBJECT", "COMPOUND")
        if re.fullmatch(PRICE, fm["attr"]):
            if fm["unit"] not in ("元", "万元") or re.search(
                "月费|年费|押金|定金|每|按|原|历史|去年|试用|首月|特价|补贴|折扣|增幅|优惠",
                owner,
            ):
                return done("CONFLICT", "PRICE_ROLE")
            if re.search(
                "押金|预付款|订金|保证金|定金|首付|尾款|另计|月费|年费|新用户|会员|满额|服务费|曾经|期间|付清|该款|此款|该价|此价|有效期|例外|还需|前提|需另|仅限|除外|适用于|加收|临时|赠品|名额有限|不提供|作废|试行|首期|试用|附注",
                t[:a] + t[b:],
            ):
                return done("PARTIAL", "RELATED_CLAUSE")
            if (
                t.count(owner.rstrip("的")) != 1
                or PERIOD.search(t)
                or BOUND.search(t)
                or DELTA.search(t)
                or re.search(
                    "取消|暂停|撤回|不再|更正|附加|折扣|停止|例外|另外|涨|降|另收|含税",
                    t,
                )
            ):
                return done("TIME_UNCLEAR", "DOCUMENT_OVERRIDE_OR_MULTIPLE_VALUES")
        if t.count(owner + qm["attr"]) != 1:
            return done("CONFLICT", "MULTIPLE_VALUES")
        return done("SUPPORTED", "IDENTICAL_TYPED_SLOT")
    for ask, pattern in [
        (
            rf"({WORD})(?:在什么地方|在哪里|在哪裡|在哪|位于哪里|位於哪裡)[？?]",
            rf"({WORD}?)(?:位于|位於|设在|設在)({WORD})。",
        ),
        (rf"什么是({WORD})[？?]", rf"({WORD}?)(?:是指|是|指的是)({WORD})。"),
        (rf"({WORD})(?:是什么|是什麼)[？?]", rf"({WORD}?)(?:是指|是|指的是)({WORD})。"),
    ]:
        x = re.fullmatch(ask, q)
        y = re.fullmatch(pattern, s)
        if (
            x
            and y
            and x[1] == y[1]
            and t.count(x[1]) == 1
            and not re.search(
                "据说|可能|或许|将|预计|计划|拟|传言|传闻|主张|疑似|或|与|及|據稱|似乎|所谓|被称",
                s,
            )
        ):
            return done("SUPPORTED", "CLOSED_DEFINITION_OR_PLACE")
    return done("LEXICAL_ONLY", "NO_TYPED_BINDING")


def variants(t, qs, pairs):
    """Ten presentation alternatives. Only G can quote the user question, after proof."""
    good = [
        (a, b, q)
        for a, b, q in pairs
        if q in qs and relation(t, a, b, q)["status"] == "SUPPORTED"
    ]
    if not good:
        return {"J": {"text": t, "answer": "证据不足，保留原文", "ranges": []}}
    a, b, q = good[0]
    s = t[a:b]
    out = {}

    def add(code, answer, rs):
        out[code] = {"text": t[:a] + answer + t[b:], "answer": answer, "ranges": rs}

    rs = [(a, b)]
    add("A", "\n\n" + s + "\n\n", rs)
    add("B", "原文摘录\n" + s, rs)
    if SCOPED.search(s):
        add("C", "适用条件与结论\n" + s, rs)
    add("D", "主体与原文陈述\n" + s, rs)
    if re.search(r"\d{4}年", s):
        add("E", "原文时间记录\n" + s, rs)
    if len(good) > 1:
        c, e, _ = good[1]
        if c >= b:
            out["F"] = {"text": t, "answer": s + "\n" + t[c:e], "ranges": rs + [(c, e)]}
    add("G", "\n\n问：" + q + "\n答：" + s + "\n\n", rs)
    add("H", "原文如何表述？\n" + s, rs)
    add("I", s + "（见原文第" + str(spans(t).index((a, b)) + 1) + "句）", rs)
    return out


def bound_slots(t, qs):
    """Choose the source first. An alternative slot cannot borrow another entity."""
    from geo.studio.engine_v3_lab import locations

    candidates = locations(t, qs)
    result = []
    for q in qs:
        hits = [(a, b, q) for a, b, z in candidates if z == q][:4]
        proved = [
            (a, b, q)
            for a, b, q in hits
            if relation(t, a, b, q)["status"] == "SUPPORTED"
        ]
        if len(proved) == 1:
            result.append(proved[0])
    return result
