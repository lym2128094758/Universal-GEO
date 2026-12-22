"""Compare bound clauses instead of treating equal sets of numbers as equal facts."""

import re
from collections import Counter
from dataclasses import dataclass

from geo.verification.numeric_normalizer import normalize

MARKER = re.compile(
    r"\d|仅|资格|应届|往届|在校|限|地点|校区|产地|生产|制造|适用|"
    r"不可|不得|不含|含住|含教材|另计|有效|每月|每年|优惠|周[一二三四五六日天]|"
    r"所有人|由.+公司|费用|售价|保修|保证|退款|认证|http[s]?://"
)
ENDS = re.compile(r"[。！？；!?;\r\n]+|(?<!\d)[，,]|[，,](?!\d)")
LEAD = re.compile(r"^\s*(?:#{1,6}[ \t]+|\*\*要点[：:]\*\*[ \t]*)")
EXPLICIT = re.compile(
    r"(?P<subject>[\u3400-\u9fffA-Za-z0-9_-]{1,24}?)"
    r"(?P<predicate>不含住宿|包含住宿|含住宿|学费|售价|价格|温度|租金|续航|适用对象|保修期|产地|限)"
    r"(?P<value>[^。；，]{0,54})$"
)


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    root: str


def clauses(text: str) -> list[str]:
    value = normalize(LEAD.sub("", text.strip(), count=1))
    return [
        re.sub(r"[ \t]+", " ", bit).strip() for bit in ENDS.split(value) if bit.strip()
    ]


def binding(clause: str) -> tuple[str, str, str] | None:
    match = EXPLICIT.fullmatch(clause)
    if not match:
        return None
    subject, predicate, value = match.groups()
    if predicate in {"含住宿", "包含住宿", "不含住宿"}:
        predicate, value = "住宿", predicate
    if predicate in {"售价", "价格"}:
        predicate = "价格"
    return subject, predicate, value.removeprefix("为").removeprefix("：")


def compare(
    before: str,
    after: str,
    root: str,
    *,
    approved: dict[str, str] | None = None,
    cited: list[str] | None = None,
) -> tuple[Finding, ...]:
    approved = approved or {}
    cited = cited or []
    if len(cited) != len(set(cited)) or not set(cited) <= approved.keys():
        return (Finding("WP13_UNAUTHORIZED_CITATION", "BLOCKED", root),)
    left, right = clauses(before), clauses(after)
    # Evidence must appear as the full independently retrieved span, not a
    # normalized approximation or a numeric coincidence. Match once only.
    if cited:
        remainder = after
        for fact in cited:
            quote = approved[fact]
            start = remainder.find(quote)
            if not quote or start < 0 or remainder.count(quote) != 1:
                return (Finding("WP13_CITATION_SPAN_MISMATCH", "BLOCKED", root),)
            remainder = remainder[:start] + remainder[start + len(quote) :]
        right = clauses(remainder)
    if left == right or (
        Counter(left) == Counter(right)
        and all(binding(clause) is not None for clause in left)
    ):
        return ()
    old_changed = list((Counter(left) - Counter(right)).elements())
    new_changed = list((Counter(right) - Counter(left)).elements())
    if any(MARKER.search(bit) for bit in old_changed + new_changed):
        codes = [Finding("WP13_FACT_BINDING_CHANGED", "BLOCKED", root)]
        if not new_changed:
            codes.append(Finding("WP13_PROTECTED_FACT_REMOVED", "BLOCKED", root))
        if any(
            re.search(r"仅|限|适用|应届|往届|在校|不含|另计", bit)
            for bit in old_changed + new_changed
        ):
            codes.append(Finding("WP13_QUALIFICATION_CHANGED", "BLOCKED", root))
        return tuple(codes)
    return (Finding("WP13_SEMANTIC_REVIEW_REQUIRED", "REVIEW_REQUIRED", root),)
