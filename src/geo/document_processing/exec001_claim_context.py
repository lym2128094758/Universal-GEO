"""Scoped context for literal source statements admitted to isolated editing."""

import re
from dataclasses import dataclass
from enum import StrEnum

from geo.document_processing.context_units import context_units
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
        r"历史|往期|旧版|原版本|旧方案|此前|过去|曾经|旧款|旧口径|过往|早期|再开放前|(?:停办|中止|取消|下线|变更|更换|退出|收官)前|上(?:一|个)?学期|去年",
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
    (
        ClaimStatus.CANCELLED,
        r"取消|撤销|终止|作废|废止|撤回|失效|下线|不再提供|停止提供",
    ),
    (ClaimStatus.SUSPENDED, r"暂停|暂缓|停办期间|停止受理"),
    (ClaimStatus.RESUMED, r"恢复|重启|重新开放"),
    (ClaimStatus.SUPERSEDED, r"替换|取代|更新版|新版|修订|更正|变更|以本版为准"),
)
_MODIFIERS = re.compile(
    r"(?:仅|只|限于|例外|除外|不同校区|分店|门店|校区|分区|地区|适用对象|工作日|节假日|特定型号|基线|对照组|统计口径)"
)
_STRUCTURAL_HEADING = re.compile(r"^(?:门店|校区|分区|地区)(?:安排|概况|介绍|一览)$")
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
_CLAIM_ACTION = re.compile(
    r"仅向.{1,28}?开放|只为.{1,28}?提供|不提供|不含|提供|支持|包含|包括|开放|保留|允许|接受|适用于|面向"
)
UPDATE_ACTION = re.compile(
    r"废止|撤回|撤销|取消|作废|停办|暂停|不再|停止|到期|终止|下线|失效|"
    r"改为|改由|改用|取代|替换|更正|恢复|仅限|只限|不适用|除外|例外|以.{1,12}为准"
)
_REVISED_AVAILABILITY = re.compile(
    r"撤下|移除|删除|撤掉|已结束|已成(?:为)?(?:历史|过往)|(?:只|仅)(?:剩|保留|提供)|"
    r"(?:一项|一个|任何).{0,6}(?:没有|不提供)|不提供(?:任何|全部)|原计划撤销"
)
_COLLECTION = re.compile(
    r"上述|以上|前述|这(?:[一二两三四五六七八九十\d]+)?项|"
    r"(?:原有|所列|以上|前述)的?[一二两三四五六七八九十\d]+项"
)
_TEACHING = re.compile(r"教学|课堂|作业|授课|教务|分组演练|教师示范")
_RESTORED = re.compile(r"(?:现已|目前已|现决定)[^。；]{0,14}(?:恢复|重新开放|继续提供)")
_DISAVOWED = re.compile(
    r"(?:传言|传闻)[^。；]{0,24}(?:不实|实际并未(?:取消|停止|撤销))"
)
_ARCHIVAL_FUNCTION = re.compile(
    r"历史(?:记录|日志|数据|档案|账单)(?=查询|检索|导出|下载|归档|功能|管理|查询功能|$)"
)
_GENERIC_TARGET = re.compile(r"^(?:服务|活动|课程|项目|安排|办理|业务|通知|功能|事项)$")
_SPLIT_OBJECTS = re.compile(r"[、，；,;]|以及|或者|与|和|及")
_QUALIFIER_TAIL = re.compile(
    r"^(?:仅|只|适用|面向|不含|不提供|例外|除外|前提|若|如|但)"
)
_DISTINCT_ACTOR = re.compile(
    r"^(?:别|其他|另(?:一|一所|一家|一处)?)(?:院|馆|校|机构|门店|单位|团队)(?:已|现|将|正式|已经|\s|$)"
)


def _objects(value: str) -> tuple[str, ...]:
    return tuple(
        item
        for x in _SPLIT_OBJECTS.split(value)
        if len(item := x.strip("。 ：）()")) >= 2
    )


def _explicit_other_subject(body: str, subject: str, event: re.Match) -> bool:
    prefix = body[: event.start()].strip().strip(" ：，,")
    if subject in prefix:
        return False
    if (
        _REFERENT.search(prefix)
        or _PRECONDITION.search(prefix)
        or prefix.startswith(("仅提供", "只提供", "仅保留", "只保留"))
        or re.search(r"此前所述|前文|前述|上述", prefix)
    ):
        return False
    if _DISTINCT_ACTOR.match(prefix):
        return True
    # Recognize an explicit name with an organization/product designator only.
    return bool(
        re.match(
            r"^[㐀-鿿A-Za-z0-9·-]{2,36}(?:学校|夜校|工坊|服务站|公司|平台|中心|校区|门店|站|馆|系统|团队|机构|产品|型号|医院|厨房|工作室|店|器|台|所|厅|室)",
            prefix,
        )
    )


def _related_update(
    body: str, subject: str, objects: tuple[str, ...], *, nearby: bool = False
) -> bool:
    for sentence in re.split(r"[。！？\n]", body):
        sentence = re.sub(r"^(?:更正|修正)[：:]\s*", "", sentence)
        availability = _REVISED_AVAILABILITY.search(sentence)
        action = UPDATE_ACTION.search(sentence) or availability
        if not action or _explicit_other_subject(sentence, subject, action):
            continue
        if _DISAVOWED.search(sentence):
            continue
        if restored := _RESTORED.search(sentence):
            earlier = sentence[: restored.start()]
            if action.start() >= restored.start() or re.search(
                r"此前|过去|上学期|上一期|原计划|暂停后", earlier
            ):
                continue
        if re.search(r"(?:尚未|没有|并未|未曾|未)\s*$", sentence[: action.start()]):
            continue
        if any(
            not _GENERIC_TARGET.fullmatch(obj) and obj in sentence for obj in objects
        ):
            return True
        if (nearby or subject in sentence) and (
            _COLLECTION.search(sentence)
            or (
                re.search(r"不提供任何教学|不再提供教学|无教学服务", sentence)
                and any(_TEACHING.search(obj) for obj in objects)
            )
        ):
            return True
        if (
            _REFERENT.search(sentence)
            or re.search(r"(?:上述|前述|此前所述|该项|前款)", sentence)
            or (subject in sentence and re.search(r"所有|整体|全部", sentence))
        ):
            return True
    return False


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


def _status(value: str) -> ClaimStatus | None:
    return next(
        (
            state
            for state, pattern in _HEADS
            if re.search(pattern, _ARCHIVAL_FUNCTION.sub("", value))
        ),
        None,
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
        if qualified is not None:
            state = qualified
            break
        if (
            _DATE.search(heading)
            or (
                _MODIFIERS.search(heading)
                and not _STRUCTURAL_HEADING.fullmatch(heading)
            )
            or _ATTRIBUTION.search(heading)
        ):
            state = ClaimStatus.UNKNOWN
            break
    conflicts = []
    if _ATTRIBUTION.search(quote):
        state = ClaimStatus.UNKNOWN
    match = _CLAIM_ACTION.search(quote, len(subject))
    attributes = _objects(quote[match.end() :]) if match else ()
    for unit in context_units(ir):
        if unit.id == str(block.block_id):
            continue
        scope = unit.heading_path == headings
        if _related_update(
            unit.text,
            subject,
            attributes,
            nearby=scope
            and unit.block_index in {block.block_index + 1, block.block_index + 2},
        ) or (
            scope
            and unit.block_index == block.block_index + 1
            and (
                _PRECONDITION.search(unit.text)
                or _REFERENT.search(unit.text)
                or _QUALIFIER_TAIL.search(unit.text)
            )
        ):
            conflicts.append(unit.id)
    # Nearby qualification within the same paragraph must travel in the excerpt.
    if block.original_text and quote != block.original_text.strip():
        earlier, _, rest = block.original_text.partition(quote)
        if (
            _REFERENT.search(rest.strip())
            or _PRECONDITION.search(rest.strip())
            or _related_update(rest, subject, attributes, nearby=True)
            or _ATTRIBUTION.search(earlier)
            or _DATE.search(earlier)
            or _status(earlier) is not None
        ):
            conflicts.append(str(block.block_id))
    evidence = tuple(dict.fromkeys(conflicts))
    if evidence and state == ClaimStatus.CURRENT:
        state = ClaimStatus.UNKNOWN
    return ClaimContext(
        subject,
        match[0] if match else "source_statement",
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
