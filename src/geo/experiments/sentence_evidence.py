"""Versioned, source-only sentence evidence and conservative claim support."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from hashlib import sha256
from uuid import UUID, uuid5

from geo.document_processing.ir import DocumentIR
from geo.document_processing.source_relations import analyze_relations
from geo.document_processing.source_understanding import ATTRIBUTION, CONDITION, TIME
from geo.experiments.subject_identity import (
    SubjectMatch,
    group_owner,
    named,
    normalized,
    resolve,
)
from geo.generation.semantic_templates import overlap

VERSION = "geo-sem-002-evidence-r1"
SENTENCES = re.compile(r"[^。！？\r\n]+[。！？]?")
PRICE = re.compile(
    r"(?P<owner>[\w·-]{2,40}?)(?:在(?P<year>\d{4}年))?(?:价格|售价|收费)(?:为|是|：|:)?(?P<value>[0-9]+(?:\.[0-9]+)?)\s*(?P<unit>万元|元)(?!\w*起)"
)
POLARITY = re.compile(
    r"(?P<owner>[\w·-]{2,40}?)(?P<negative>不含|不提供|不包含|包含|提供|含)(?P<object>住宿|退款|接送)"
)
YEAR = re.compile(
    r"(?P<owner>[\w·-]{2,40}?)在(?P<year>\d{4})年(?P<verb>开放|启用|开通|开始)"
)
QUANTITY = re.compile(r"(\d+(?:\.\d+)?)\s*(万元|元|人|分钟|天|小时|年|次|米|公斤|%|℃)")
PLACE = re.compile(r"(?:位于|地点为)([\u3400-\u9fff]{2,20})(?=[，；。]|$)")
REFERENCE = re.compile(r"(?:^|[，；。])\s*(?:该|其|它|上述|前者|后者)[\u3400-\u9fff]*")
NEGATION = re.compile(r"不得|不含|不提供|不包含|未|不能|并非|不可")
COMPARE = re.compile(r"低于|高于|相比|较|优于|不如")
MULTI = re.compile(r"[？?；;，,]|分别是什么|以及")
TIMING_HINT = re.compile(
    r"(?:备考|准备|复习|训练|筹备).{0,12}(?:周期|启动|提前|起点)|(?:提前|周期).{0,12}(?:备考|准备|复习|训练|筹备)"
)


class Support(StrEnum):
    SUPPORTED = "SUPPORTED"
    PARTIAL_SUPPORT = "PARTIAL_SUPPORT"
    EXTERNAL_FACT_REQUIRED = "EXTERNAL_FACT_REQUIRED"
    CONTRADICTED = "CONTRADICTED"
    IRRELEVANT = "IRRELEVANT"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Evidence:
    article_version_id: UUID
    block_id: UUID
    sentence_id: UUID
    evidence_id: UUID
    byte_start: int
    byte_end: int
    text: str
    predicate: str
    subject: str | None = None
    object: str | None = None
    numeric_value: str | None = None
    unit: str | None = None
    time: tuple[str, ...] = ()
    space: str | None = None
    audience: tuple[str, ...] = ()
    qualifiers: tuple[str, ...] = ()
    negated: bool | None = None
    comparison: str | None = None
    attribution: str | None = None
    confidence: str = "UNKNOWN"
    extraction_method: str = "SOURCE_SPAN_RULE"
    source_status: str = "ARTICLE_ASSERTION"
    truth_status: str = "UNVERIFIED"
    fact_authorization: str = "NOT_APPROVED"
    version: str = VERSION
    parent_evidence_ids: tuple[UUID, ...] = ()
    subject_candidates: tuple[str, ...] = ()
    context_block_ids: tuple[UUID, ...] = ()
    table_header: str | None = None
    subject_binding: str = "UNBOUND"
    subject_forms: tuple[str, ...] = ()


@dataclass(frozen=True)
class Subquestion:
    text: str
    attribute: str
    status: Support
    candidate_evidence: tuple[UUID, ...]
    support_ids: tuple[UUID, ...]
    contradiction_ids: tuple[UUID, ...]
    missing_fact: str | None
    reason: str
    qualifiers: tuple[str, ...]
    query_subject_phrase: str | None = None
    query_subject: str | None = None
    subject_match: SubjectMatch = SubjectMatch.OMITTED


@dataclass(frozen=True)
class Sufficiency:
    question: str
    intent_source: str
    topical: bool | None
    status: Support
    subquestions: tuple[Subquestion, ...]
    structure_allowed: bool
    edit_necessity: str
    execution_eligible: bool = False
    publication_eligible: bool = False


def _verified(raw: bytes, ir: DocumentIR) -> None:
    if sha256(raw).hexdigest() != ir.content_sha256:
        raise ValueError("Sentence evidence requires the retained source bytes.")


def extract(raw: bytes, ir: DocumentIR) -> tuple[Evidence, ...]:
    _verified(raw, ir)
    relations = analyze_relations(raw, ir)
    output = []
    for block in ir.blocks:
        if (
            block.block_type not in {"PARAGRAPH", "LIST_ITEM", "TABLE_CELL"}
            or block.source_byte_start is None
        ):
            continue
        start = block.source_byte_start
        source = raw[start : block.source_byte_end].decode()
        for m in SENTENCES.finditer(source):
            left = start + len(source[: m.start()].encode())
            text = m[0]
            if not text.strip():
                continue
            right = left + len(text.encode())
            time = tuple(TIME.findall(text))
            attribution = ATTRIBUTION.search(text)
            qualifier = tuple(CONDITION.findall(text))
            place = PLACE.search(text)
            comparison = COMPARE.search(text)
            sentence = uuid5(ir.article_version_id, f"{block.block_id}:{left}:{right}")
            common = {
                "article_version_id": ir.article_version_id,
                "block_id": block.block_id,
                "sentence_id": sentence,
                "byte_start": left,
                "byte_end": right,
                "text": text,
                "time": time,
                "qualifiers": qualifier,
                "space": place[1] if place else None,
                "attribution": attribution[0] if attribution else None,
                "comparison": comparison[0] if comparison else None,
            }
            structural_predicate = (
                "table_cell_unbound"
                if block.block_type == "TABLE_CELL"
                else "reference_unresolved"
                if REFERENCE.search(text)
                else "timing_context"
                if TIMING_HINT.search(text)
                else "sentence"
            )
            output.append(
                Evidence(
                    **common,
                    evidence_id=sentence,
                    predicate=structural_predicate,
                    negated=True if NEGATION.search(text) else None,
                )
            )
            if block.block_type == "TABLE_CELL":
                continue
            for ordinal, span in enumerate(
                re.finditer(r"[^，；,:：]+", text.strip("。！？"))
            ):
                clause = span[0].strip()
                if bound := _explicit(clause):
                    a = left + len(
                        text[
                            : span.start() + len(span[0]) - len(span[0].lstrip())
                        ].encode()
                    )
                    output.append(
                        Evidence(
                            **(
                                common
                                | {
                                    "byte_start": a,
                                    "byte_end": a + len(clause.encode()),
                                    "text": clause,
                                    "qualifiers": tuple(CONDITION.findall(clause)),
                                    "time": tuple(TIME.findall(clause)),
                                    "comparison": None,
                                }
                            ),
                            evidence_id=uuid5(sentence, f"claim:{ordinal}"),
                            parent_evidence_ids=(sentence,),
                            confidence="EXPLICIT_SAME_CLAUSE",
                            subject_binding="EXPLICIT_CLAUSE_SUBJECT",
                            **bound,
                        )
                    )
            for quantity in QUANTITY.finditer(text):
                left_q = left + len(text[: quantity.start()].encode())
                output.append(
                    Evidence(
                        **(
                            common
                            | {
                                "byte_start": left_q,
                                "byte_end": left_q + len(quantity[0].encode()),
                                "text": quantity[0],
                            }
                        ),
                        evidence_id=uuid5(sentence, f"quantity:{quantity.start()}"),
                        predicate="quantity_unbound",
                        numeric_value=quantity[1],
                        unit=quantity[2],
                        parent_evidence_ids=(sentence,),
                    )
                )
    sentences = [item for item in output if item.evidence_id == item.sentence_id]
    indexed = {b.block_id: b for b in ir.blocks}
    for group in relations["groups"]:
        predicate = "services" if group["kind"] == "ORDINAL_ITEMS" else "audience"
        block_id = UUID(group["block_id"])
        context = group["context"]
        text = raw[context["byte_start"] : context["byte_end"]].decode()
        # An ordinal list alone might describe results, risks, or a ranking.
        if predicate == "services" and not re.search(
            r"服务|课程|环节|流程|功能|项目", text
        ):
            continue
        owner_ids = tuple(
            row.sentence_id
            for row in sentences
            if row.block_id == block_id
            and row.byte_start < context["byte_end"]
            and row.byte_end > context["byte_start"]
        )
        if not owner_ids:
            continue
        block = indexed[block_id]
        previous = [
            (str(b.block_id), b.original_text or "")
            for b in ir.blocks[max(0, block.block_index - 3) : block.block_index]
            if b.heading_path == block.heading_path and b.block_type == "PARAGRAPH"
        ]
        owner, binding, forms, context_ids = group_owner(
            predicate,
            group["lead"]["text"],
            block.heading_path[-1] if len(block.heading_path) > 1 else "",
            previous,
        )
        for item in group["items"]:
            span = item.get("explanation", item)
            value = raw[span["byte_start"] : span["byte_end"]].decode()
            item_sentence = next(
                row.sentence_id
                for row in sentences
                if row.sentence_id in owner_ids
                and row.byte_start <= span["byte_start"] < row.byte_end
            )
            output.append(
                Evidence(
                    ir.article_version_id,
                    block_id,
                    item_sentence,
                    uuid5(item_sentence, f"{predicate}:{span['byte_start']}"),
                    span["byte_start"],
                    span["byte_end"],
                    value,
                    predicate,
                    subject=owner,
                    object=value,
                    subject_binding=binding,
                    subject_forms=forms,
                    context_block_ids=tuple(UUID(k) for k in context_ids),
                    audience=(value,) if predicate == "audience" else (),
                    qualifiers=tuple(CONDITION.findall(value)),
                    confidence="EXPLICIT_SOURCE_GROUP" if owner else "UNKNOWN",
                    parent_evidence_ids=owner_ids,
                    extraction_method="SOURCE_RELATIONS_GROUP",
                )
            )
    return _references(ir, output)


def _references(ir: DocumentIR, output: list[Evidence]) -> tuple[Evidence, ...]:
    blocks = {b.block_id: b for b in ir.blocks}
    positions = {b.block_id: b.block_index for b in ir.blocks}
    headers = {}
    for b in ir.blocks:
        if (
            b.block_type == "TABLE_CELL"
            and b.attributes.get("header")
            and b.parent_block_id
        ):
            row = blocks[b.parent_block_id]
            headers[(row.parent_block_id, b.attributes.get("column"))] = b
    bound = [e for e in output if e.subject]
    records = []
    for e in output:
        if e.predicate == "reference_unresolved":
            left = positions[e.block_id]
            candidates = [
                endpoint
                for endpoint in bound
                if endpoint.byte_end <= e.byte_start
                and left - 2 <= positions[endpoint.block_id] <= left
                and blocks[endpoint.block_id].heading_path
                == blocks[e.block_id].heading_path
            ]
            e = replace(
                e,
                subject_candidates=tuple(dict.fromkeys(x.subject for x in candidates)),
                parent_evidence_ids=tuple(
                    dict.fromkeys(x.evidence_id for x in candidates)
                ),
            )
        elif e.predicate == "table_cell_unbound":
            cell = blocks[e.block_id]
            parent = blocks.get(cell.parent_block_id)
            table = blocks.get(parent.parent_block_id) if parent else None
            header = (
                headers.get((parent.parent_block_id, cell.attributes.get("column")))
                if parent
                else None
            )
            if table and header:
                context = next(
                    (
                        b
                        for b in reversed(ir.blocks[: table.block_index])
                        if b.block_type == "PARAGRAPH"
                        and b.heading_path == table.heading_path
                    ),
                    None,
                )
                e = replace(
                    e,
                    table_header=header.normalized_text,
                    context_block_ids=(
                        header.block_id,
                        *((context.block_id,) if context else ()),
                    ),
                )
        records.append(e)
    return tuple(records)


def _explicit(clause: str) -> dict | None:
    if (m := PRICE.fullmatch(clause)) and named(m["owner"]):
        return {
            "subject": m["owner"],
            "predicate": "price",
            "object": m["value"],
            "numeric_value": m["value"],
            "unit": m["unit"],
        }
    if (m := POLARITY.fullmatch(clause)) and named(m["owner"]):
        return {
            "subject": m["owner"],
            "predicate": m["object"],
            "object": m["object"],
            "negated": m["negative"].startswith("不"),
        }
    if (m := YEAR.fullmatch(clause)) and named(m["owner"]):
        return {
            "subject": m["owner"],
            "predicate": "opening_year",
            "object": m["year"],
            "numeric_value": m["year"],
            "unit": "年",
        }
    return None


def _needs(question: str) -> tuple[tuple[str, str], ...]:
    parts = [part.strip() for part in MULTI.split(question) if part.strip()]
    needs = []
    patterns = {
        "fee_method": r"收费方式|怎么收费|计费方式",
        "price": r"价[格钱]|多少钱|售价|学费|收费(?!方式)",
        "location": r"地点|地址|在哪里",
        "model": r"型号",
        "staff": r"师资|老师|讲师",
        "numeric": r"统计数字|样本|多少人|占比",
        "conditions": r"限制条件|适用条件",
        "refund": r"退款|退费",
        "住宿": r"住宿",
        "audience": r"适合|适用人群|哪些人|面向谁",
        "services": r"课程.{0,5}服务|有哪些服务|服务项目|开设.{0,6}课程|提供的服务|有.{1,22}服务吗",
        "opening_year": r"\d{4}年.{0,5}(?:开放|开通|启用)",
        "timing": r"什么时候|何时|多早|几时|几点",
        "evaluation": r"怎么样|值不值得|评价|第三方效果",
        "comparison": r"区别|对比|比较",
    }
    for part in parts:
        attributes = [
            key for key, pattern in patterns.items() if re.search(pattern, part)
        ]
        for attribute in attributes or ["unclassified"]:
            if (attribute, part) not in needs:
                needs.append((attribute, part))
    return tuple(needs)


def assess(
    question: str,
    items: Sequence[Evidence],
    ranked_blocks: Sequence[UUID],
    *,
    approved_aliases: Mapping[str, Sequence[str]] | None = None,
    context_subject: str | None = None,
) -> Sufficiency:
    if not question.strip() or len(question) > 4096 or not _needs(question):
        raise ValueError("A bounded, non-empty question is required.")
    aliases = approved_aliases or {}
    by_block = set(ranked_blocks)
    forms: dict[str, set[str]] = {}
    for item in items:
        if item.subject:
            forms.setdefault(item.subject, set()).update(item.subject_forms)
    topic: bool | None = None
    carried = context_subject
    results = []
    for attribute, part in _needs(question):
        identity = resolve(part, attribute, forms, aliases, carried)
        if identity.subject and identity.match in {
            SubjectMatch.EXACT,
            SubjectMatch.APPROVED_ALIAS,
        }:
            carried = identity.subject
        relevant = [e for e in items if e.predicate == attribute]
        grouped = attribute in {"services", "audience"}
        anonymous = (
            identity.match == SubjectMatch.OMITTED
            and not forms
            and grouped
            and len({e.block_id for e in relevant}) == 1
        )
        compatible = [
            e
            for e in relevant
            if (identity.subject is not None and e.subject == identity.subject)
            or (
                anonymous
                and not e.subject
                and e.subject_binding == "UNBOUND_GROUP_SUBJECT"
            )
        ]
        matched = [e for e in compatible if e.block_id in by_block]
        fallback = grouped and not matched and bool(compatible)
        if fallback:
            matched = compatible
        scope_mismatch = False
        if matched and attribute == "price" and (year := re.search(r"\d{4}年", part)):
            dated = [item for item in matched if year[0] in item.time]
            scope_mismatch = not dated
            matched = dated
        missing = None
        support_ids = contradictions = ()
        binding = SubjectMatch.CONTEXT_INHERITED if anonymous else identity.match
        reason = "ATTRIBUTION_OR_ANSWER_NOT_PROVEN"
        status = Support.UNKNOWN
        if identity.match == SubjectMatch.UNRESOLVED_REFERENCE:
            reason = "UNRESOLVED_QUERY_REFERENCE"
        elif identity.match == SubjectMatch.AMBIGUOUS and attribute not in {
            "comparison",
            "evaluation",
            "unclassified",
        }:
            reason = "AMBIGUOUS_QUERY_SUBJECT"
        elif scope_mismatch:
            status, reason, missing = (
                Support.EXTERNAL_FACT_REQUIRED,
                "QUERY_YEAR_DIFFERS_FROM_SOURCE_YEAR",
                attribute,
            )
        elif matched:
            status, reason = _status(part, attribute, matched)
            if fallback:
                reason += "_DOCUMENT_STRUCTURE_FALLBACK"
            if status == Support.SUPPORTED:
                support_ids = tuple(e.evidence_id for e in matched)
            elif status == Support.CONTRADICTED:
                contradictions = tuple(e.evidence_id for e in matched)
            elif status == Support.EXTERNAL_FACT_REQUIRED:
                missing = attribute
            topic = True
        elif (
            attribute == "timing"
            and identity.phrase
            and (
                hints := tuple(
                    e.evidence_id
                    for e in items
                    if e.predicate == "timing_context"
                    and e.block_id in by_block
                    and _event_form(identity.phrase) in _event_form(e.text)
                )
            )
        ):
            status, reason, missing = (
                Support.PARTIAL_SUPPORT,
                "TIMING_CONTEXT_WITHOUT_BOUND_START",
                "明确的时间起点及适用条件",
            )
            support_ids = hints
            topic = True
        elif identity.match == SubjectMatch.NOT_IN_ARTICLE and attribute not in {
            "evaluation",
            "comparison",
        }:
            status, reason = Support.IRRELEVANT, "QUERY_SUBJECT_NOT_IN_ARTICLE"
        elif identity.subject and relevant and not compatible:
            binding, reason = (
                SubjectMatch.MISMATCH,
                "ATTRIBUTE_NOT_BOUND_TO_QUERY_SUBJECT",
            )
        elif attribute in {
            "evaluation",
            "comparison",
            "price",
            "refund",
            "opening_year",
        }:
            status, reason, missing = (
                Support.EXTERNAL_FACT_REQUIRED,
                "NO_SOURCE_CLAIM_FOR_REQUIRED_ATTRIBUTE",
                attribute,
            )
        elif attribute == "unclassified" and not any(
            overlap(part, e.text) >= 2 for e in items if e.block_id in by_block
        ):
            status, reason = Support.IRRELEVANT, "NO_ANCHORED_SOURCE_MATCH"
        candidates = [
            e.evidence_id
            for e in items
            if e in relevant
            and (e.block_id in by_block or grouped)
            or e.block_id in by_block
            and e.evidence_id == e.sentence_id
        ]
        results.append(
            Subquestion(
                part,
                attribute,
                status,
                tuple(candidates),
                support_ids,
                contradictions,
                missing,
                reason,
                tuple(dict.fromkeys(q for e in matched for q in e.qualifiers)),
                identity.phrase,
                identity.subject,
                binding,
            )
        )
    if topic is None and all(r.status == Support.IRRELEVANT for r in results):
        topic = False
    statuses = {x.status for x in results}
    if Support.CONTRADICTED in statuses:
        overall = Support.CONTRADICTED
    elif len(statuses) == 1:
        overall = results[0].status
    elif Support.SUPPORTED in statuses or Support.PARTIAL_SUPPORT in statuses:
        overall = Support.PARTIAL_SUPPORT
    else:
        overall = Support.UNKNOWN
    structure = overall == Support.SUPPORTED and bool(
        any(
            r.attribute in {"audience", "services"} and len(r.support_ids) > 1
            for r in results
        )
    )
    return Sufficiency(
        question,
        "VERSIONED_DETERMINISTIC_QUERY_RULES",
        topic,
        overall,
        tuple(results),
        structure,
        "STRUCTURE_REVIEW" if structure else "NO_EDIT_JUSTIFIED_BY_QUERY",
    )


def _event_form(text: str) -> str:
    return re.sub(r"(?<=\d{4})年(?=[\u3400-\u9fff])", "", normalized(text))


def _status(part: str, attribute: str, matched: list[Evidence]) -> tuple[Support, str]:
    if attribute in {"audience", "services"}:
        if len({e.block_id for e in matched}) != 1:
            return Support.UNKNOWN, "MULTIPLE_SOURCE_GROUPS"
        if re.search(
            r"是否|能否|有没有|服务吗|课程吗|人员吗|学生吗|人群吗", part
        ) or not re.search(
            r"哪些人|哪类|面向谁|哪些学生|哪些群体|有哪些|请列出|包括什么|包含什么",
            part,
        ):
            return Support.UNKNOWN, "UNVERIFIED_QUERY_PREMISE"
        return Support.SUPPORTED, "SOURCE_GROUP_EXPLICIT_SCOPE"
    if attribute == "price":
        requested_year = re.search(r"\d{4}年", part)
        if requested_year:
            matched = [item for item in matched if requested_year[0] in item.time]
            if not matched:
                return (
                    Support.EXTERNAL_FACT_REQUIRED,
                    "QUERY_YEAR_DIFFERS_FROM_SOURCE_YEAR",
                )
        elif any(item.time or item.space or item.qualifiers for item in matched):
            return Support.UNKNOWN, "PRICE_SCOPE_NOT_SPECIFIED"
        if re.search(r"仅|只限|除外|不含|在[\u3400-\u9fff]{2,20}(?:地区|门店)", part):
            return Support.UNKNOWN, "QUERY_PRICE_QUALIFIER_NOT_ATTESTED"
    values = {(row.object, row.unit, row.negated) for row in matched}
    if len(values) != 1:
        return Support.UNKNOWN, "MULTIPLE_VALUES_WITHOUT_COMPARABLE_SCOPE"
    actual = matched[0]
    if attribute == "price" and (
        price := re.search(r"(\d+(?:\.\d+)?)\s*(万元|元)", part)
    ):
        if actual.unit != price[2]:
            return Support.UNKNOWN, "UNIT_COMPARABILITY_UNPROVEN"
        if actual.numeric_value != price[1]:
            return Support.CONTRADICTED, "MISMATCH_IN_SAME_BOUND_SUBJECT_AND_UNIT"
    if (
        attribute == "住宿"
        and re.search(r"属实|是真的吗|对吗", part)
        and actual.negated != bool(re.search(r"不含|不提供|不包含", part))
    ):
        return Support.CONTRADICTED, "ASSERTED_PREMISE_CONTRADICTS_SOURCE_POLARITY"
    if attribute == "opening_year" and actual.numeric_value not in part:
        return Support.EXTERNAL_FACT_REQUIRED, "QUERY_YEAR_DIFFERS_FROM_SOURCE_YEAR"
    return Support.SUPPORTED, "SOURCE_ANSWERS_ATTRIBUTE_WITH_ORIGINAL_POLARITY"
