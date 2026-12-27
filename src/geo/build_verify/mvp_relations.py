"""Closed, directional evidence proof for shadow review. Not a writing authority."""

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from geo.build_strategy import fingerprint

N = r"[零〇一二三四五六七八九十百千万两0-9]+(?:\.[0-9]+)?"
NAME = r"(?:样机|设备|机组|终端|车辆|仪器|型号|站点|系统|节点)[A-Z甲乙丙丁一二三四五六七八九0-9]{1,6}"
ATTR = (
    r"(?:实测续航|充电耗时|额定功率|平均用时|可用时长|水温|容量|流量|处理量|响应时间)"
)
VALUE = rf"(?P<value>{N})(?P<unit>分钟|小时|千瓦|台|升|次|℃|毫秒)"
BODY = rf"(?P<entity>{NAME})(?:的)?(?P<attribute>{ATTR})(?:为|是|：){VALUE}"
COND = rf"在(?P<temperature>{N})℃(?:且|、)(?P<mode>静音|低功耗|节能|恒温|标准)模式下"
CONTEXT = r"(?:(?:据|依据)(?P<source>甲站|乙站|北站|南站|研究院|检测中心)(?:报告|记录)，)?(?:(?P<year>20[0-9]{2})年(?P<region>华东|华北|西区|东区|本市)的(?P<sample>[0-9]+)台样本中，)?"
CLAIM = rf"(?P<entity>{NAME})(?P<polarity>不支持|支持|可能|保证|曾经|目前|禁止|允许|仅允许|必须)(?P<object>启用|联网|预约|离线运行|延期|通行|运行)(?:，(?P<exception>检修日|节假日|夜间)除外)?"
REL = rf"(?P<entity>{NAME})(?P<relation>高于|低于|先于|晚于|导致|接替|不低于|不高于)(?P<object>{NAME})"
FORMS = [
    re.compile(CONTEXT + v + "。")
    for v in (
        COND + "，" + BODY,
        BODY + "（" + COND + "）",
        BODY + "，条件为" + COND,
        BODY,
        CLAIM,
        REL,
    )
]
TABLE = re.compile(rf"\|(?P<entity>{NAME})\|(?P<attribute>{ATTR})\|{VALUE}\|")
HEADER = "|主体|属性|测量值|\n|---|---|---|"


@dataclass(frozen=True)
class Grant:
    fact_id: str
    statement: str
    source: str
    evidence_hash: str
    start: datetime
    end: datetime
    active: bool


def parse(text):
    """Consume every character, including headings. Unknown clauses cannot disappear."""
    facts = []
    heading = ""
    if text.startswith(HEADER + "\n"):
        for row in text.splitlines()[2:]:
            match = TABLE.fullmatch(row)
            if not match:
                return None
            facts.append(("table", tuple(sorted(match.groupdict().items()))))
    else:
        for block in text.split("\n\n"):
            if re.fullmatch(r"#{1,3} [^。\n]{1,40}", block):
                heading = block
                facts.append(("heading", block))
                continue
            block = block.removeprefix("- ")
            if not block.endswith("。"):
                return None
            for part in block[:-1].split("。"):
                match = next(
                    (m for pat in FORMS if (m := pat.fullmatch(part + "。"))), None
                )
                if match is None:
                    return None
                fields = tuple(
                    sorted(
                        (k, v) for k, v in match.groupdict().items() if v is not None
                    )
                )
                facts.append((heading, fields))
    return facts or None


def compare(
    original,
    candidate,
    *,
    version,
    contract="rewrite",
    required=(),
    query="",
    grant=None,
    at=None,
    fact_id="",
    frozen=(),
):
    def verdict(status, why, **detail):
        return {
            "status": status,
            "reason": why,
            "contract": contract,
            "authorized_for_save": False,
            **detail,
        }

    if (
        version != fingerprint(original)
        or not original.strip()
        or not candidate.strip()
    ):
        return verdict("BLOCKED", "STALE_OR_EMPTY")
    if frozen and original != candidate:
        return verdict("BLOCKED", "FROZEN_SCOPE")
    if contract not in ("structure", "rewrite", "summary", "qa", "supplement"):
        raise ValueError("Unsupported contract")
    if contract == "supplement":
        if (
            not isinstance(grant, Grant)
            or not fact_id
            or grant.fact_id != fact_id
            or not grant.active
            or not grant.source
            or not grant.statement
            or grant.evidence_hash != fingerprint(grant.statement)
            or at is None
            or not grant.start <= at < grant.end
        ):
            return verdict("BLOCKED", "NO_CURRENT_GRANT")
        if (
            candidate
            != original + "\n\n" + grant.statement + "〔" + grant.source + "〕"
        ):
            return verdict("BLOCKED", "UNBOUND_ADDITION")
        return verdict("PASS", "EXACT_AUTHORIZED_APPEND")
    if original == candidate and contract in ("rewrite", "structure"):
        return verdict("PASS", "IDENTITY")
    before = parse(original)
    after = parse(candidate)
    if not before or not after:
        return verdict(
            "REVIEW_REQUIRED",
            "OUTSIDE_GRAMMAR",
            parsed_before=bool(before),
            parsed_after=bool(after),
        )
    base, now = Counter(before), Counter(after)
    removed, added = list((base - now).elements()), list((now - base).elements())
    if added:
        return verdict("BLOCKED", "NEW_OR_REBOUND", added=added, missing=removed)
    if contract in ("summary", "qa"):
        if not required or any(
            type(i) is not int or i < 0 or i >= len(before) for i in required
        ):
            return verdict("REVIEW_REQUIRED", "CORE_NOT_BOUND")
        if Counter(before[i] for i in required) - now:
            return verdict("BLOCKED", "CORE_MISSING")
        if contract == "qa":
            selected = [
                dict(before[i][1]) for i in required if before[i][0] != "heading"
            ]
            if len(selected) != 1 or not query:
                return verdict("REVIEW_REQUIRED", "AMBIGUOUS_QUERY")
            f = selected[0]
            if "attribute" not in f or query not in (
                f["entity"] + "的" + f["attribute"] + "是多少？",
                f["entity"] + f["attribute"] + "是多少？",
            ):
                return verdict("REVIEW_REQUIRED", "NO_QUESTION_BINDING")
            if (
                sum(
                    1
                    for h, y in before
                    if h != "heading"
                    and dict(y).get("entity") == f["entity"]
                    and dict(y).get("attribute") == f["attribute"]
                )
                != 1
            ):
                return verdict("REVIEW_REQUIRED", "MULTIPLE_ANSWERS")
    elif removed:
        return verdict("BLOCKED", "CLAIM_DROPPED", missing=removed)
    if contract == "structure" and Counter(original.split("\n\n")) != Counter(
        candidate.split("\n\n")
    ):
        return verdict("REVIEW_REQUIRED", "STRUCTURE_CHANGED_PROSE")
    if [x for x in before if x[0] == "heading"] != [
        x for x in after if x[0] == "heading"
    ]:
        return verdict("REVIEW_REQUIRED", "CHAPTER_ORDER")
    return verdict(
        "PASS",
        "RELATION_BIJECTION" if not removed else "BOUND_SUBSET",
        facts=len(after),
        omitted=len(removed),
    )
