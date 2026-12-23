"""Independent offline context and claim checks over retained WP13 articles."""

import re

from geo.document_processing.context_units import context_units
from geo.document_processing.ir import DocumentIR
from geo.verification.fact_gate import Finding

_PREFIX = "**摘要：** "
_ORDINALS = tuple("①②③④⑤")
_CONTEXT_GUARD = re.compile(
    r"停办|停招|曾经|过往|往期|历史|早期|旧(?:版|款|方案|口径)|前一版本|此前|原版本|上学期|去年|"
    r"尚未|未获|未经|草案|拟议|提案|筹备|预计|将来|未来|计划|暂定|待(?:定|确认|审批|批准)|下季度|下一期|即将|"
    r"试点|试运[行转]|演练|内测|预览|体验期|实验室|试运营|试营业|"
    r"停办|停招|停止(?:招生|提供|受理|办理)|终止|撤销|暂停|中止|过期|到期|取消|作废|废止|撤回|失效|结束|收官|下线|"
    r"恢复|重启|重新开放|再开放前|改版|取代|替换|新版|修订|更正|"
    r"仅|限于|例外|除外|校区|门店|地区|分区|统计口径|对照组|"
    r"传闻|据称|受访|宣传|用户评价|顾客评价|第三方|访问反馈|\d{4}年|截至|有效期"
)
_UPDATE = re.compile(
    r"取消|终止|作废|废止|撤回|失效|到期|停办|停招|停止|撤销|暂停|结束|封存|下线|不再|恢复|改为|改由|改用|"
    r"取代|替换|以.{0,16}为准|更正|只限|仅限|除外|例外|不适用|撤下|撤掉|移除|删除|"
    r"成为历史|已成过往|已成历史|仅剩|只剩|只保留|仅保留|不提供任何"
)
_POINTER = re.compile(
    r"上述|以上|前文|此前所述|前述|该项|该服务|这个服务|本项|所有|这些|原有|前款"
)
_RISKY_ATTRIBUTION = re.compile(
    r"传闻|据称|自称|用户评价|顾客评价|宣传称|第三方|评价称|受访|引述"
)
_PARTS = re.compile(r"[、，；,;]|以及|或者|与|和|及")
_ARCHIVE_TITLE = re.compile(
    r"历史(?:记录|日志|数据|档案|账单)(?=查询|检索|导出|下载|归档|功能|管理|$)"
)
_GENERIC_SECTION = re.compile(r"^(?:地区|校区|门店|分区)(?:概况|安排|一览|介绍)$")
_AUTHOR_END = re.compile(
    r"(?:学校|夜校|工坊|服务站|公司|平台|中心|校区|门店|站|馆|系统|团队|机构|产品|型号|医院|院|厨房|工作室|店|器|台|所|厅|室)(?:已|现|将|正式|已经|均|$)"
)
_GENERIC = frozenset(
    {"服务", "活动", "项目", "业务", "安排", "办理", "课程", "功能", "事项"}
)
_SUBJECT_BOUNDARY = re.compile(
    r"仅在|仅向|只在|只对|只为|提供|支持|包含|包括|适用于|面向|要求|允许|保留|开放|接受|不提供|不含|须|可"
)
_VALUE = re.compile(r"\d+(?:\.\d+)?")
_GROUP_REFERENCE = re.compile(
    r"以上|上述|前述|所列|这[一二两三四五六七八九十\d]*项|"
    r"原有的?[一二两三四五六七八九十\d]+项"
)
_SCOPE_RETRACTION = re.compile(r"(?:不(?:再)?提供|没有|取消).{0,4}教学服务")
_PAST_ONLY = re.compile(r"(?:仅限|只限).{0,12}(?:去年|旧版|旧款|上学期|上一期)")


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


def _matches_update(
    text: str, owner: str, targets: tuple[str, ...], *, adjacent: bool = False
) -> bool:
    for line in re.split(r"[。！？\n]", text):
        line = re.sub(r"^(?:更正|修正)[：:]\s*", "", line)
        event = _UPDATE.search(line)
        if event is None:
            continue
        prefix = line[: event.start()].strip()
        if re.search(r"(?:尚未|没有|并未|未曾|未)$", prefix):
            continue
        if re.search(r"(?:传言|传闻).{0,24}(?:不实|实际并未(?:取消|停止|撤销))", line):
            continue
        restoration = re.search(
            r"(?:现(?:已|重新|决定)|目前已).{0,12}(?:开放|恢复|继续提供)", line
        )
        if restoration and (
            event.start() >= restoration.start()
            or re.search(
                r"原计划|上学期|此前|上一期|暂停后", line[: restoration.start()]
            )
        ):
            continue
        if (
            owner not in line
            and _AUTHOR_END.search(prefix)
            and not _POINTER.search(prefix)
        ):
            continue
        if any(part in line for part in targets):
            return True
        if adjacent or owner in line:
            if _GROUP_REFERENCE.search(line) or (
                owner in line and _PAST_ONLY.search(line)
            ):
                return True
            if _SCOPE_RETRACTION.search(line) and any(
                re.search(r"教学|作业|教师|演练|授课", target) for target in targets
            ):
                return True
        if _POINTER.search(line) or (
            owner in line and re.search(r"所有|整体|全部", line)
        ):
            return True
    return False


def summary_findings(
    raw: bytes, source: DocumentIR, candidate: DocumentIR
) -> list[Finding]:
    """Recover written claims, heading ancestry and contextual updates independently."""
    claims = _summary_lines(candidate)
    if claims is None:
        return [_finding("WP13_EXEC001_SUMMARY_FORMAT_INVALID", "summary")]
    rows = list(_evidence_blocks(raw, source))
    results = []
    units = context_units(source)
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
            _CONTEXT_GUARD.search(_ARCHIVE_TITLE.sub("", section))
            and not _GENERIC_SECTION.fullmatch(section)
            for section in (*block.heading_path, title)
        ):
            results.append(_finding("WP13_EXEC001_HEADING_SCOPE_LOST", key))
        if _RISKY_ATTRIBUTION.search(raw_block[: occurrence.end()]):
            results.append(_finding("WP13_EXEC001_ATTRIBUTION_UNRESOLVED", key))
        if _CONTEXT_GUARD.search(raw_block[: occurrence.start()]):
            results.append(_finding("WP13_EXEC001_PRECEDING_SCOPE_LOST", key))
        parts = _SUBJECT_BOUNDARY.split(claim.removeprefix("结论："), maxsplit=1)
        head = parts[0]
        targets = tuple(
            token
            for item in _PARTS.split(parts[1] if len(parts) == 2 else "")
            if len(token := item.strip("。 ：")) > 1 and token not in _GENERIC
        )
        events = any(
            _matches_update(
                unit.text,
                head,
                targets,
                adjacent=unit.heading_path == block.heading_path
                and 0 < unit.block_index - block.block_index <= 2,
            )
            or (
                unit.block_index == block.block_index + 1
                and unit.heading_path == block.heading_path
                and unit.text.startswith(
                    ("仅", "只限", "例外", "除外", "若", "不过", "前提")
                )
            )
            for unit in units
            if unit.id != str(block.block_id)
        )
        tail = raw_block[occurrence.end() :].strip()
        if (
            events
            or _matches_update(tail, head, targets, adjacent=True)
            or (
                tail
                and (
                    _POINTER.search(tail)
                    or tail.startswith(("但", "除", "若", "仅", "例外"))
                )
                and _UPDATE.search(tail)
            )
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
