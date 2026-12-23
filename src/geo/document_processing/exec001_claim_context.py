"""Scoped context for literal source statements admitted to isolated editing."""

import re
from dataclasses import dataclass
from enum import StrEnum

from geo.document_processing.ir import Block, DocumentIR


class ClaimStatus(StrEnum):
    CURRENT = "CURRENT"
    HISTORICAL = "HISTORICAL"
    FUTURE = "FUTURE"
    TENTATIVE = "TENTATIVE"
    TRIAL = "TRIAL"
    ENDED = "ENDED"
    CANCELLED = "CANCELLED"
    SUSPENDED = "SUSPENDED"
    RESUMED = "RESUMED"
    SUPERSEDED = "SUPERSEDED"
    UNKNOWN = "UNKNOWN"


_HEADS = (
    (
        ClaimStatus.HISTORICAL,
        r"历史|往期|旧版|原版本|旧方案|此前|过去|曾经|旧款|旧口径|再开放前|(?:停办|中止|取消|下线|变更|更换|退出|收官)前|上(?:一|个)?学期|去年",
    ),
    (
        ClaimStatus.FUTURE,
        r"未来|下一(?:期|阶段)|预计|筹备|计划|拟推出|即将|待开通|下季度",
    ),
    (
        ClaimStatus.TENTATIVE,
        r"暂定|待定|待审批|草案|提案|拟议|未审批|尚未批准|征求意见|待确认",
    ),
    (
        ClaimStatus.TRIAL,
        r"试运[行转]|试营业|试运营|试点|测试版|体验期|实验室|内测|演练",
    ),
    (ClaimStatus.ENDED, r"已结束|停止招生|已结项|结束后|停办|不再招"),
    (ClaimStatus.CANCELLED, r"取消|撤销|终止|作废|下线|不再提供|停止提供"),
    (ClaimStatus.SUSPENDED, r"暂停|暂缓|停办期间|停止受理"),
    (ClaimStatus.RESUMED, r"恢复|重启|重新开放"),
    (ClaimStatus.SUPERSEDED, r"替换|取代|更新版|新版|修订|更正|变更|以本版为准"),
)
_MODIFIERS = re.compile(
    r"(?:仅|只|限于|例外|除外|不同校区|分店|门店|校区|分区|地区|适用对象|工作日|节假日|特定型号|基线|对照组|统计口径)"
)
_DATE = re.compile(
    r"\d{4}\s*年|截至|有效期|有效至|期满|自.{1,12}起|\d+\s*(?:月|日)(?:起|前|后|限定)"
)
_REFERENT = re.compile(
    r"^(?:自[^。；，,]{1,18}(?:起|后|以来)[，,]?)?(?:上述|这些|该项|该服务|该班|此项|此服务|前文|前述|原有|前款|本文|所有)"
)
_STATE_EVENT = re.compile(
    r"(?:已|现|均|全部|已经|将|正式|即日起).{0,8}(?:停办|终止|取消|暂停|恢复|下线|作废|停止|撤销|到期)|(?:不再|改为|改由|取代|停止招生|仅限于|不包含|不适用|应以).{0,22}"
)
_PRECONDITION = re.compile(
    r"^(?:如|若|当|如果|只有|仅在|仅限|除|另有|但|不过|前提|受限于)"
)
_ATTRIBUTION = re.compile(
    r"据称|传闻|用户评价|顾客评价|第三方(?:认为|称|评测)|自称|宣传(?:称|资料)|有望|据介绍|受访者|引述"
)
_NEGATION = re.compile(r"不再|不含|不得|不能|禁止|未|不提供|尚无")
_CHANGING_OBJECTS = frozenset(
    {
        "服务",
        "课程",
        "招生",
        "预约",
        "退款",
        "办理",
        "权限",
        "订单",
        "工况",
        "原价",
        "价格",
        "承诺",
        "地区",
        "版本",
        "开放",
        "样本",
        "项目",
        "档期",
    }
)


@dataclass(frozen=True)
class ClaimContext:
    subject_id: str
    predicate: str
    object: str
    claim_status: ClaimStatus
    heading_scope: tuple[str, ...]
    source_sentence_id: str
    source_paragraph_id: str
    source_byte_range: tuple[int, int]
    temporal_scope: tuple[str, ...]
    negation_scope: tuple[str, ...]
    condition_ids: tuple[str, ...]
    exception_ids: tuple[str, ...]
    superseded_by: tuple[str, ...]
    supporting_evidence: tuple[str, ...]
    contradicting_evidence: tuple[str, ...]
    authorization: str
    confidence_state: str

    @property
    def standalone(self) -> bool:
        return (
            self.claim_status == ClaimStatus.CURRENT and not self.contradicting_evidence
        )


def _status(value: str) -> ClaimStatus:
    return next(
        (state for state, pattern in _HEADS if re.search(pattern, value)),
        ClaimStatus.CURRENT,
    )


def classify(
    ir: DocumentIR,
    block: Block,
    quote: str,
    subject: str,
    sentence_id: str,
    left: int,
    right: int,
) -> ClaimContext:
    headings = block.heading_path
    state = ClaimStatus.CURRENT
    for heading in (
        *headings,
        ir.blocks[0].normalized_text
        if ir.blocks and ir.blocks[0].block_type == "TITLE"
        else "",
    ):
        qualified = _status(heading)
        if qualified != ClaimStatus.CURRENT:
            state = qualified
            break
        if (
            _DATE.search(heading)
            or _MODIFIERS.search(heading)
            or _ATTRIBUTION.search(heading)
        ):
            state = ClaimStatus.UNKNOWN
            break
    conflicts = []
    if _ATTRIBUTION.search(quote):
        state = ClaimStatus.UNKNOWN
    # A later state event with an anaphor is unresolved by default. Do not bind it
    # to whichever earlier sentence happened to be selected for the summary.
    for other in ir.blocks:
        if other.block_type != "PARAGRAPH" or other.block_id == block.block_id:
            continue
        body = (other.original_text or "").strip()
        if not body or other.source_byte_start is None:
            continue
        shares = other.heading_path == headings
        effect = _STATE_EVENT.search(body)
        continued = _REFERENT.search(body) or _PRECONDITION.search(body)
        looks_relevant = subject in body and any(
            word in quote and word in body for word in _CHANGING_OBJECTS
        )
        if (effect and (continued or looks_relevant)) or (
            shares and continued and other.block_index == block.block_index + 1
        ):
            conflicts.append(str(other.block_id))
    # Nearby qualification within the same paragraph must travel in the excerpt.
    if block.original_text and quote != block.original_text.strip():
        earlier, _, rest = block.original_text.partition(quote)
        if (
            _REFERENT.search(rest.strip())
            or _PRECONDITION.search(rest.strip())
            or _STATE_EVENT.search(rest)
            or _ATTRIBUTION.search(earlier)
            or _DATE.search(earlier)
            or _status(earlier) != ClaimStatus.CURRENT
        ):
            conflicts.append(str(block.block_id))
    evidence = tuple(dict.fromkeys(conflicts))
    if evidence and state == ClaimStatus.CURRENT:
        state = ClaimStatus.UNKNOWN
    return ClaimContext(
        subject,
        "source_statement",
        quote,
        state,
        headings,
        sentence_id,
        str(block.block_id),
        (left, right),
        tuple(_DATE.findall(quote)),
        tuple(_NEGATION.findall(quote)),
        tuple(
            f"{sentence_id}:condition:{m.start()}" for m in _MODIFIERS.finditer(quote)
        ),
        tuple(
            f"{sentence_id}:exception:{m.start()}"
            for m in re.finditer(r"除外|例外|除非", quote)
        ),
        evidence,
        (sentence_id,),
        evidence,
        "ORIGINAL_ASSERTION_ONLY",
        "EXACT_WITH_CONTEXT" if state == ClaimStatus.CURRENT else "UNKNOWN",
    )
