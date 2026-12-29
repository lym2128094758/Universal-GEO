"""Generate neutral reading questions from complete declarative source sentences."""

import re

from geo.studio.bt2_binding import relation
from geo.studio.engine_v3_guard import spans
from geo.studio.engine_v3_lab import grams
from geo.studio.engine_v4_oava import DEPEND, LIFE, NEG
from geo.studio.fix001_qa import BOUND, DELTA, PERIOD
from geo.studio.fix001_source import source_binding, source_slots

NOUN = r"[\u3400-\u9fffA-Za-z·]{2,21}"
FORM = re.compile(
    rf"({NOUN}?)(是指|指的是|定義為|定义为|位于|位於|座落於|坐落在|是一种|是一種|是一座|是一所|是一個|是一个)([^。！？、：，;；\d\n]{{3,65}})。"
)
CONTEXT = re.compile(
    "不|未|无|無|传言|傳言|认为|認為|可能|通常|一般|据说|據說|当时|當時|因此|两个|兩個|该|該|曾|原为|原為|仅|僅|提到|本文|下文|上文|认为|認為|表示|称为|稱為|属于|屬於|特色|的一年|过去|過去"
)
BAD_OWNER = re.compile(
    "在|于|於|常|都|已|与|與|及|和|有|的|其|总|總|這|这|所|并|並|还|還|由|据|據|是否|之间|之間|称为|稱為"
)
OVERRIDE = re.compile(
    "更正|訂正|取消|廢止|作废|作廢|此处无效|此處無效|遷至|迁至|误写|誤寫|旧地址|舊地址|原文有誤|此前|前者|後者|后者"
)


def proposition(source, a, b):
    sentence = source[a:b]
    m = FORM.fullmatch(sentence)
    if not m:
        return None
    noun, k, value = m.groups()
    if (
        BAD_OWNER.search(noun)
        or any(
            p.search(sentence)
            for p in (CONTEXT, BOUND, PERIOD, DELTA, LIFE, NEG, DEPEND)
        )
        or OVERRIDE.search(source)
    ):
        return None
    if (
        source.count(sentence) != 1
        or len(
            re.findall(
                re.escape(noun) + r"(?:是|位于|位於|定義|定义|指的|坐落|座落)", source
            )
        )
        != 1
    ):
        return None
    q = noun + ("在哪里？" if k in ("位于", "位於", "座落於", "坐落在") else "是什么？")
    if q in source:
        return None
    return q, noun, k, value


def derived_slots(source, questions):
    yield from source_slots(source, questions)
    qwords = [grams(q) for q in questions]
    old = set(source_slots(source, questions))
    seen = set()
    for a, b in spans(source):
        record = proposition(source, a, b)
        if record is None:
            continue
        q, noun, _k, value = record
        shared = max((len(grams(noun + value) & w) for w in qwords), default=0)
        if (
            q in questions
            or q in seen
            or (a, b, q) in old
            or (shared < 2 and not any(noun in z for z in questions))
        ):
            continue
        seen.add(q)
        yield a, b, q


def derive(source, a, b, q):
    state = relation(source, a, b, q)
    if state["reason"] == "OTHER_VERSION_OR_SCOPE":
        return state
    existing = source_binding(source, a, b, q)
    if existing["status"] == "SUPPORTED":
        return existing
    typed = proposition(source, a, b)
    if typed is None or typed[0] != q:
        return relation(source, a, b, q)
    return {
        "status": "SUPPORTED",
        "source_span": [a, b],
        "question": q,
        "subject": typed[1],
        "predicate": typed[2],
        "answer": typed[3],
        "reason": "GENERATED_FROM_EXACT_FACT",
    }
