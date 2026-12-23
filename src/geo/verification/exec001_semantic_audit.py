"""Independent offline context and claim checks over retained WP13 articles."""

import re

from geo.document_processing.ir import DocumentIR
from geo.verification.fact_gate import Finding

_PREFIX = "**摘要：** "
_ORDINALS = tuple("①②③④⑤")
_CONTEXT_GUARD = re.compile(
    r"停办|停招|曾经|过往|往期|历史|早期|旧(?:版|款|方案|口径)|前一版本|此前|原版本|上学期|去年|"
    r"尚未|未获|未经|草案|拟议|提案|筹备|预计|将来|未来|计划|暂定|待(?:定|确认|审批|批准)|下季度|下一期|即将|"
    r"试点|试运[行转]|演练|内测|预览|体验期|实验室|试运营|试营业|"
    r"停办|停招|停止(?:招生|提供|受理|办理)|终止|撤销|暂停|中止|过期|到期|取消|作废|结束|下线|"
    r"恢复|重启|重新开放|再开放前|改版|取代|替换|新版|修订|更正|"
    r"仅|限于|例外|除外|校区|门店|地区|分区|统计口径|对照组|"
    r"传闻|据称|受访|宣传|用户评价|第三方|访问反馈|\d{4}年|截至|有效期"
)
_UPDATE = re.compile(
    r"取消|终止|作废|到期|停办|停招|停止|撤销|暂停|结束|封存|下线|不再|恢复|改为|改由|"
    r"取代|替换|以.{0,16}为准|更正|仅限|除外|例外|不适用"
)
_POINTER = re.compile(
    r"上述|以上|前文|此前所述|前述|该项|该服务|这个服务|本项|所有|这些|原有|前款"
)
_RISKY_ATTRIBUTION = re.compile(
    r"传闻|据称|自称|用户评价|顾客评价|宣传称|第三方|评价称|受访|引述"
)
_ATTRIBUTES = (
    "提供",
    "包含",
    "保留",
    "支持",
    "开放",
    "课程",
    "招生",
    "服务",
    "维护",
    "预约",
    "工况",
    "样本",
    "退款",
    "价格",
    "权限",
    "办理",
    "续航",
    "保修",
)
_SUBJECT_BOUNDARY = re.compile(
    r"仅在|仅向|只在|只对|只为|提供|支持|包含|包括|适用于|面向|要求|允许|保留|开放|接受|不提供|不含|须|可"
)
_VALUE = re.compile(r"\d+(?:\.\d+)?")


def _finding(note: str, key: str) -> Finding:
    return Finding(note, "BLOCKED", key)


def _summary_lines(candidate: DocumentIR) -> list[str] | None:
    blocks = [
        b
        for b in candidate.blocks
        if b.block_type == "PARAGRAPH" and (b.original_text or "").startswith(_PREFIX)
    ]
    if len(blocks) != 1:
        return None
    tail = blocks[0].original_text[len(_PREFIX) :]
    markers = re.findall(r"[①②③④⑤]", tail)
    claims = [x.strip() for x in re.split(r"[①②③④⑤]", tail)[1:]]
    if (
        not tail.startswith("①")
        or not 3 <= len(claims) <= 5
        or markers != list(_ORDINALS[: len(claims)])
        or len(set(claims)) != len(claims)
        or any(not claim.endswith("。") for claim in claims)
    ):
        return None
    return claims


def _evidence_blocks(raw: bytes, ir: DocumentIR):
    for row in ir.blocks:
        if row.block_type == "PARAGRAPH" and row.source_byte_start is not None:
            yield row, raw[row.source_byte_start : row.source_byte_end].decode()


def summary_findings(
    raw: bytes, source: DocumentIR, candidate: DocumentIR
) -> list[Finding]:
    """Recover written claims, heading ancestry and contextual updates independently."""
    claims = _summary_lines(candidate)
    if claims is None:
        return [_finding("WP13_EXEC001_SUMMARY_FORMAT_INVALID", "summary")]
    rows = list(_evidence_blocks(raw, source))
    results = []
    for index, claim in enumerate(claims, 1):
        key = f"summary:{index}"
        # Exact complete statement rather than a substring inside a different claim.
        matched = [
            (row, text, match)
            for row, text in rows
            if (
                match := re.search(
                    r"(?:(?<=。)|^)\s*" + re.escape(claim) + r"(?=\s*|$)", text
                )
            )
        ]
        if len(matched) != 1:
            code = (
                "WP13_EXEC001_SOURCE_STATEMENT_AMBIGUOUS"
                if matched
                else "WP13_EXEC001_SOURCE_STATEMENT_ABSENT"
            )
            results.append(_finding(code, key))
            continue
        block, raw_block, occurrence = matched[0]
        title = next(
            (b.normalized_text for b in source.blocks if b.block_type == "TITLE"), ""
        )
        if any(
            _CONTEXT_GUARD.search(section) for section in (*block.heading_path, title)
        ):
            results.append(_finding("WP13_EXEC001_HEADING_SCOPE_LOST", key))
        if _RISKY_ATTRIBUTION.search(raw_block[: occurrence.end()]):
            results.append(_finding("WP13_EXEC001_ATTRIBUTION_UNRESOLVED", key))
        if _CONTEXT_GUARD.search(raw_block[: occurrence.start()]):
            results.append(_finding("WP13_EXEC001_PRECEDING_SCOPE_LOST", key))
        head = _SUBJECT_BOUNDARY.split(claim.removeprefix("结论："), maxsplit=1)[0]
        terms = tuple(token for token in _ATTRIBUTES if token in claim)
        events = [
            text
            for other, text in rows
            if other.block_id != block.block_id
            and _UPDATE.search(text)
            and (
                _POINTER.search(text)
                or (
                    len(head) > 1
                    and head in text
                    and any(term in text for term in terms)
                )
            )
        ]
        tail = raw_block[occurrence.end() :].strip()
        if events or (
            tail
            and (
                _POINTER.search(tail)
                or tail.startswith(("但", "除", "若", "仅", "例外"))
            )
            and _UPDATE.search(tail)
        ):
            results.append(_finding("WP13_EXEC001_CONTEXT_UPDATE_UNRESOLVED", key))
    return results


def numeric_findings(
    before: str, after: str, operation: str, quote: str, key: str
) -> list[Finding]:
    """Compare the cited complete clause to the independently parsed candidate value."""
    if operation == "OP_06A":
        head = before.removesuffix("。")
        if not (
            after == quote
            and quote.startswith(head)
            and after.endswith("。")
            and bool(_VALUE.findall(head))
            and _VALUE.findall(after) == _VALUE.findall(before)
        ):
            return [_finding("WP13_EXEC001_NUMERIC_EVIDENCE_CHANGED", key)]
        return []
    match = re.fullmatch(r"([^（）]+)（([^（）]+)）。", after)
    if (
        match is None
        or match[1] + "。" != before
        or quote not in {f"{match[1]}，{match[2]}。", f"{match[1]}；{match[2]}。"}
    ):
        return [_finding("WP13_EXEC001_NUMERIC_EVIDENCE_CHANGED", key)]
    return []
