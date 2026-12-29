"""Derive a reading question from a closed source assertion, never from a model."""

import re

from geo.studio.engine_v3_guard import spans
from geo.studio.engine_v4_oava import COMPARISON, DEPEND, LIFE, NEG
from geo.studio.fix001_qa import BOUND, DELTA, PERIOD

# Require a complete declarative definition or location in a single sentence.
FORM = re.compile(r"([\u3400-\u9fffA-Za-z·]{2,16})(是|位于|位於)([^。！？\n]{3,160})。")
EXCLUDE = re.compile(
    r"的|與|和|及|被|曾|其|從|从|后|为|為|有|又|主要|除|因|且|仍|並|都|更|常|则|則|也|最|于|於|是|在|時|而|再|到|相|或|另|可能|当|該|该|稱|称|据|據|由|以|据说"
)
AMBIGUOUS = re.compile(
    r"^(?:由|以|于|於|在|否|從|从|為|因|最|當|当|為了|怎|什么|什麼|谁|誰|如何|何|已|與|和|指由|經|有|位於|经过|依照)|传闻|傳聞|可能|据说|猜测|承诺|保证|推测|所謂|传说|傳說|\?|[;；：:<>「」‘’“”]|如果|不再|未曾|曾經|推定|暫時|原先|据称|據稱|優惠|適用|聲稱|僅有|價格|价格|费用|費用|服务|服務|政策|条件|條件|訂正|後來|原址|舊址|此前"
)


def source_slots(t, qs):
    for a, b in spans(t):
        s = t[a:b]
        m = FORM.fullmatch(s)
        if not m:
            continue
        owner, verb, value = m.groups()
        if re.search(
            r"押金|年费|月费|元|款项|有效|市价|套餐|试行|活動期間|据称|推斷|估計|临时|暫定|特價|优惠|促銷|必須|第一位|先生|女士|教宗|出生",
            value,
        ):
            continue
        if re.search(
            r"^(?:若|如|为|该|上述|前述|何|谁|誰|什麼|什么|所有|仅|全体)|(?:應|可|将|必|應當|本来|據說|也许|似乎|恐怕|曾經|都|已經|曾|尚|原|并|可能|应该|可以|或许|能|本來|被認為)$",
            owner,
        ):
            continue
        if (
            not any(owner in q for q in qs)
            or EXCLUDE.search(owner)
            or DEPEND.search(owner)
        ):
            continue
        if any(
            p.search(s)
            for p in (NEG, LIFE, PERIOD, BOUND, DELTA, COMPARISON, AMBIGUOUS)
        ) or AMBIGUOUS.search(value):
            continue
        if len(re.findall(re.escape(owner) + r"(?:是|位於|位于)", t)) != 1:
            continue
        if t.count(s) != 1 or re.search(
            "作废|撤销|取消|更正|勘误|有误|错误|有誤|錯誤|遷至|迁至|改为|改為|并非|並非",
            t,
        ):
            continue
        q = owner + ("是什么？" if verb == "是" else "在哪里？")
        if q not in qs and q not in t:
            yield a, b, q


def source_binding(t, a, b, q):
    if (a, b, q) not in set(source_slots(t, [t[a:b]])):
        return {"status": "UNANSWERABLE"}
    m = FORM.fullmatch(t[a:b])
    return {
        "status": "SUPPORTED",
        "source_span": [a, b],
        "query": q,
        "subject": m[1],
        "predicate": m[2],
        "answer": m[3],
        "reason": "GENERATED_FROM_DECLARATION",
    }
