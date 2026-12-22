"""Subject identity for source-only evidence, with narrow, inspectable matching."""

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

NAME = r"[\w·《》-]{2,42}"
REFERENTIAL = re.compile(r"^(?:它|他们|她们|他|她|前者|后者|其|该|上述|这个|那个)")
PRESENTATION = re.compile(
    rf"^(?P<label>{NAME})(?:总监|负责人|经理|主任|代表)[^，。；：]{{1,16}}(?:介绍|表示|说明)[，：:]"
)
SCOPE_LINK = re.compile(r"这一方案|本方案|该方案|本项目|该项目|上述安排|该课程")
GROUP_SUBJECT = {
    "audience": re.compile(
        rf"(?:^|[。；，])\s*(?P<owner>{NAME}?)(?:仅|只)?(?:适用于|适合|适配|面向)"
    ),
    "services": re.compile(
        rf"(?:^|[。；，])\s*(?P<owner>{NAME}?)(?:设置|设有|提供|包含|包括|开设)"
    ),
}
ANONYMOUS = re.compile(
    r"^(?:本|该|此|以下|以上|这[一项个套]|前述|上述|同一|它|其|报道|发布会|机构|产品|服务|课程)[\w·-]*$"
)
QUESTION_PREFIX = re.compile(
    r"^(?:请问|请列出|帮我查一下|我想了解|我想知道|请说明|据说|购买|想买)\s*"
)
FOCUS = {
    "audience": r"适合|适用人群|面向谁",
    "services": r"有哪些|提供|包含|包括|开设|有(?:没有)?(?=.{0,30}(?:课|服务|接送|项目))|课程.{0,5}服务|服务项目",
    "price": r"在?\d{4}年|价格|价钱|售价|学费|收费|要付|多少钱|卖多少",
    "fee_method": r"收费方式|怎么收费|计费方式",
    "refund": r"能否|可以|退款|退费",
    "住宿": r"是否|能否|包含|不含|含|提供|住宿",
    "opening_year": r"在?\d{4}年|哪年|何时",
    "timing": r"应该|什么时候|何时|多早|几时|几点",
    "location": r"地点|地址|在哪|位于",
    "model": r"产品型号|型号",
    "staff": r"师资|老师|讲师",
    "numeric": r"统计数字|样本|多少人|占比",
    "conditions": r"限制条件|适用条件|约束",
    "evaluation": r"怎么样|值不值得|有没有|评价|有独立",
    "comparison": r"和|与|区别|对比|比较",
}


class SubjectMatch(StrEnum):
    EXACT = "EXACT"
    APPROVED_ALIAS = "APPROVED_ALIAS"
    CONTEXT_INHERITED = "CONTEXT_INHERITED"
    MISMATCH = "MISMATCH"
    NOT_IN_ARTICLE = "NOT_IN_ARTICLE"
    AMBIGUOUS = "AMBIGUOUS"
    OMITTED = "OMITTED"
    UNRESOLVED_REFERENCE = "UNRESOLVED_REFERENCE"


@dataclass(frozen=True)
class QuerySubject:
    phrase: str | None
    subject: str | None
    match: SubjectMatch


def normalized(value: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value).strip()).casefold()


def yearless(value: str) -> str:
    """Verify the exact source form independently of a leading edition number."""
    return re.sub(r"^\d{2}(?:\d{2})?年?(?=[\u3400-\u9fff])", "", normalized(value))


def named(text: str) -> str | None:
    value = text.strip(" ：:，,。、“”‘’的")
    return (
        value if re.fullmatch(NAME, value) and not ANONYMOUS.fullmatch(value) else None
    )


def group_owner(
    attribute: str,
    prefix: str,
    heading: str,
    before: Sequence[tuple[str, str]],
) -> tuple[str | None, str, tuple[str, ...], tuple[str, ...]]:
    """Bind a list to an explicit owner or a tracked section introduction."""
    direct = [
        owner
        for m in GROUP_SUBJECT[attribute].finditer(prefix)
        if (owner := named(m["owner"]))
    ]
    scoped = named(re.split(r"[：:]", heading, maxsplit=1)[0]) if heading else None
    introductions = [
        (key, body, match)
        for key, body in before
        if (match := PRESENTATION.search(body))
    ]
    views = tuple(dict.fromkeys(match["label"] for _, _, match in introductions))
    linked = (
        scoped
        and len(views) == 1
        and all(scoped in body[match.end() :] for _, body, match in introductions)
    )
    if linked and (
        direct
        and all(yearless(scoped).endswith(normalized(value)) for value in direct)
        or not direct
        and SCOPE_LINK.search(prefix)
    ):
        forms = tuple(dict.fromkeys((*views, yearless(scoped), *direct)))
        return (
            scoped,
            "VERIFIED_SECTION_CONTEXT",
            forms,
            tuple(key for key, _, _ in introductions),
        )
    if len(set(direct)) == 1:
        return direct[0], "EXPLICIT_GROUP_SUBJECT", (), ()
    return (
        None,
        "AMBIGUOUS_GROUP_SUBJECT" if direct else "UNBOUND_GROUP_SUBJECT",
        (),
        (),
    )


def query_phrase(text: str, attribute: str) -> str | None:
    value = QUESTION_PREFIX.sub("", text).strip()
    if attribute == "audience" and (
        m := re.fullmatch(r"哪些人可(?:参加或)?(?:参加|使用)(?P<owner>.+)", value)
    ):
        return m["owner"].strip()
    if attribute == "services" and re.match(r"^(?:课程|服务|有哪些|提供|包括)", value):
        return None
    if match := re.search(FOCUS.get(attribute, r"(?!)"), value):
        return value[: match.start()].rstrip(" 的与和，、,") or None
    return None


def resolve(
    text: str,
    attribute: str,
    source_forms: Mapping[str, set[str]],
    aliases: Mapping[str, Sequence[str]],
    context: str | None,
) -> QuerySubject:
    if re.search(r"^(?:它|他|她|前者|后者)|由它", text):
        return QuerySubject(None, None, SubjectMatch.UNRESOLVED_REFERENCE)
    phrase = query_phrase(text, attribute)
    if phrase and REFERENTIAL.match(phrase):
        return QuerySubject(phrase, None, SubjectMatch.UNRESOLVED_REFERENCE)
    if (
        phrase
        and re.search(r"和|与|、", phrase)
        and not any(normalized(phrase) == normalized(name) for name in source_forms)
    ):
        return QuerySubject(phrase, None, SubjectMatch.AMBIGUOUS)
    if not phrase:
        if context in source_forms:
            return QuerySubject(None, context, SubjectMatch.CONTEXT_INHERITED)
        if len(source_forms) == 1:
            return QuerySubject(
                None, next(iter(source_forms)), SubjectMatch.CONTEXT_INHERITED
            )
        return QuerySubject(
            None, None, SubjectMatch.AMBIGUOUS if source_forms else SubjectMatch.OMITTED
        )
    value = normalized(phrase)
    matches = {}
    for name, forms in source_forms.items():
        if value == normalized(name):
            matches[name] = SubjectMatch.EXACT
        elif any(value == normalized(alias) for alias in aliases.get(name, ())):
            matches[name] = SubjectMatch.APPROVED_ALIAS
        elif any(value == normalized(form) for form in forms):
            matches[name] = SubjectMatch.CONTEXT_INHERITED
    if len(matches) == 1:
        subject, match = next(iter(matches.items()))
        return QuerySubject(phrase, subject, match)
    return QuerySubject(
        phrase, None, SubjectMatch.AMBIGUOUS if matches else SubjectMatch.NOT_IN_ARTICLE
    )
