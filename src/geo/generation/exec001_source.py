"""Source-bound, deterministic recipes for the GEO-EXEC-001 isolated gateway."""

import re
from dataclasses import asdict, dataclass
from hashlib import sha256
from uuid import uuid5

from geo.document_processing.context_units import context_units
from geo.document_processing.exec001_claim_context import (
    UPDATE_ACTION,
    ClaimContext,
    classify,
)
from geo.document_processing.ir import DocumentIR
from geo.experiments.sentence_evidence import extract

PROFILE = "geo-exec001-deterministic-v1"
VERSION = "1.0.0"
SUMMARY = "STR_CORE_0002"
NUMERIC = "STR_CORE_0006"
OPS = {SUMMARY: "OP_02B", NUMERIC: "OP_06B"}
UNIT_OPERATION = "OP_06A"
NUMERIC_OPERATIONS = frozenset({UNIT_OPERATION, OPS[NUMERIC]})
OPERATIONS = frozenset({OPS[SUMMARY], *NUMERIC_OPERATIONS})
MAX_SUMMARY_CHARS = 200  # Frozen STR_CORE_0002 metadata.
MAX_NUMBER_SENTENCE = 65  # Frozen STR_CORE_0006 metadata.
LABEL = "**摘要：** "
ALREADY_SUMMARY = re.compile(
    r"^(?:#{1,6}\s*|\*\*)?(?:摘要|要点|内容提要|执行摘要)[：:\s*]", re.MULTILINE
)
SUBJECT_STANDALONE = re.compile(
    r"^([\u3400-\u9fffA-Za-z0-9·-]{2,24}?)(仅在|只在|要求|允许|接受|不含|不提供|提供|保留|支持|位于|包含|包括|适用于|面向|开放|须|仅向|只对|可|采用)"
)
AMBIGUOUS = re.compile(
    r"^(?:该|其|这|那|上述|前者|后者|但是|除外|仅|如果|如需)|\[|\]|https?://"
)
NUMBER = re.compile(r"(?<![\d.])\d+(?:\.\d+)?(?![\d.])")
QUALIFIER = re.compile(r"仅|只|除外|不得|不含|未|如果|条件|截至|样本|试验|实验")
CONDITION = re.compile(
    r"(?:，|；)(测试工况为|试验条件为|实验条件为|统计样本为)([^。！？；\r\n]+)。(?:\s*)$"
)
UNSAFE_SCOPE = re.compile(
    r"[（()）\[\]<>]|https?://|对照组|另一|其他型号|无法确定|(?:不|未)知|或取消"
)


@dataclass(frozen=True)
class Binding:
    block_id: str
    sentence_id: str
    source_byte_start: int
    source_byte_end: int
    source_sha256: str
    subject_id: str
    fact_id: str
    predicate: str
    object: str
    numeric_value: str | None
    unit: str | None
    qualifier_ids: tuple[str, ...]
    negation: bool | None
    authorization_state: str = "ORIGINAL_ASSERTION_ONLY"
    confidence_state: str = "EXACT_SOURCE_SPAN"
    claim_context: ClaimContext | None = None


@dataclass(frozen=True)
class Edit:
    key: str
    before: str
    after: str
    bindings: tuple[Binding, ...]
    operation_id: str = OPS[SUMMARY]

    def ledger(self) -> list[dict]:
        # Tuples are normalized for JSON persistence and plan wire comparison.
        return [
            {key: value for key, value in asdict(b).items() if key != "claim_context"}
            | {"qualifier_ids": list(b.qualifier_ids)}
            for b in self.bindings
        ]


def _paragraphs(raw, blocks):
    for item in blocks:
        if item["type"] != "PARAGRAPH" or item["byte_start"] is None:
            continue
        yield item, raw[item["byte_start"] : item["byte_end"]].decode()


def _summary_groups(ir, paragraphs, lead_end):
    headings = [b for b in ir.blocks if b.heading_level == 2]
    if headings:
        if lead_end > headings[0].source_byte_start:
            return []
        limits = [h.source_byte_start for h in headings[1:]] + [float("inf")]
        return [
            [
                span
                for span in paragraphs
                if heading.source_byte_end <= span["byte_start"] < limit
            ]
            for heading, limit in zip(headings, limits, strict=True)
        ]
    # The paste IR can recover standalone paragraphs without Markdown markers.
    return [[span] for span in paragraphs if span["byte_start"] >= lead_end]


def _subject(text):
    literal = text.removeprefix("结论：")
    matched = SUBJECT_STANDALONE.match(literal)
    return matched[1] if matched and not AMBIGUOUS.search(literal) else None


def summary(raw: bytes, ir: DocumentIR, blocks: list[dict]) -> Edit | None:
    """Extract literal complete claims after checking document-level context."""
    if ALREADY_SUMMARY.search(raw.decode()) or ir.input_format != "markdown":
        return None
    paragraphs = list(_paragraphs(raw, blocks))
    if not paragraphs or paragraphs[0][0]["frozen"]:
        return None
    lead, before = paragraphs[0]
    groups = _summary_groups(ir, [block for block, _ in paragraphs], lead["byte_end"])
    if not groups:
        return None
    has_h2 = any(b.heading_level == 2 for b in ir.blocks)
    if has_h2 and not 3 <= len(groups) <= 5:
        return None
    safe = {b["block_id"] for b in blocks if not b["frozen"]}
    lookup = {b.block_id: b for b in ir.blocks}
    rows = [
        row
        for row in extract(raw, ir)
        if str(row.block_id) in safe
        and row.evidence_id == row.sentence_id
        and row.predicate in {"sentence", "timing_context"}
    ]
    chosen = []
    updates = context_units(ir)
    headings = [b for b in ir.blocks if b.heading_level == 2]
    for index, group in enumerate(groups):
        members = {b["block_id"] for b in group}
        matched = None
        for row in rows:
            if str(row.block_id) not in members:
                continue
            text = row.text
            identifier = _subject(text)
            if identifier and text.endswith("。") and text not in before:
                matched = row, identifier
                break
        if matched is None:
            if has_h2:
                heading = headings[index]
                end = (
                    headings[index + 1].source_byte_start
                    if index + 1 < len(headings)
                    else len(raw)
                )
                notices = [
                    u for u in updates if heading.source_byte_end <= u.byte_start < end
                ]
                has_update = any(UPDATE_ACTION.search(u.text) for u in notices)
                if not has_update or not all(
                    UPDATE_ACTION.search(u.text) or u.kind == "TABLE_ROW"
                    for u in notices
                ):
                    return None
            continue
        row, identifier = matched
        if any(b.object == row.text for b in chosen):
            return None
        context = classify(
            ir,
            lookup[row.block_id],
            row.text,
            identifier,
            str(row.sentence_id),
            row.byte_start,
            row.byte_end,
        )
        if not context.standalone:
            return None
        chosen.append(
            Binding(
                str(row.block_id),
                str(row.sentence_id),
                row.byte_start,
                row.byte_end,
                ir.content_sha256,
                identifier,
                str(row.sentence_id),
                "original_statement",
                row.text,
                None,
                None,
                tuple(
                    str(uuid5(row.sentence_id, f"q:{m.start()}"))
                    for m in QUALIFIER.finditer(row.text)
                ),
                row.negated,
                claim_context=context,
            )
        )
    if not 3 <= len(chosen) <= 5:
        return None
    compact = LABEL + " ".join(
        f"{marker}{binding.object}" for marker, binding in zip("①②③④⑤", chosen)
    )
    if len(compact) > MAX_SUMMARY_CHARS:
        return None
    newline = "\r\n" if b"\r\n" in raw else "\n"
    return Edit(lead["block_id"], before, compact + newline * 2 + before, tuple(chosen))


def numeric(
    raw: bytes,
    ir: DocumentIR,
    blocks: list[dict],
    approved: dict,
    evidence: str,
    *,
    retained_origin: str | None = None,
) -> Edit | None:
    """Bind one explicitly repeated subject, predicate, amount and unit."""
    entity, unit, value = (
        approved.get("entity_key"),
        approved.get("unit"),
        approved.get("value"),
    )
    if (
        approved.get("attribute") != "condition_spec"
        or approved.get("source_tier") not in {"A", "B"}
        or not all(isinstance(x, str) and x for x in (entity, unit))
        or type(value) not in {str, int, float}
        or not NUMBER.fullmatch(str(value))
        or approved.get("source_article_version_id")
        != (retained_origin or str(ir.article_version_id))
        or approved.get("evidence_sha256") != sha256(evidence.encode()).hexdigest()
    ):
        return None
    match = CONDITION.search(evidence)
    if not evidence.startswith(entity) or (match and UNSAFE_SCOPE.search(match[2])):
        return None
    if not match and (
        not evidence.endswith("。")
        or unit
        not in {
            "毫米",
            "厘米",
            "米",
            "克",
            "千克",
            "公斤",
            "秒",
            "分钟",
            "小时",
            "天",
            "兆帕",
            "摄氏度",
            "℃",
        }
    ):
        return None
    head = evidence[: match.start()] if match else evidence.removesuffix("。")
    if not head.endswith(f"{value}{unit}") or NUMBER.findall(head[len(entity) :]) != [
        str(value)
    ]:
        return None
    predicate = head[len(entity) : -len(f"{value}{unit}")]
    if not re.fullmatch(
        r"(?:的)?[\u3400-\u9fff]{2,20}(?:为|达到|可达|最长为|最高为)", predicate
    ):
        return None
    # Preserve exact qualifiers; the governed source is a separate, unchanged paragraph.
    bare = head if match else head.removesuffix(unit)
    target = [(p, t) for p, t in _paragraphs(raw, blocks) if t == bare + "。"]
    quote = [(p, t) for p, t in _paragraphs(raw, blocks) if t == evidence]
    if len(target) != 1 or len(quote) != 1 or target[0][0]["frozen"]:
        return None
    p, before = target[0]
    other, _ = quote[0]
    if other["byte_start"] <= p["byte_end"]:
        return None
    suffix = evidence[match.start() + 1 :].removesuffix("。") if match else ""
    after = f"{head}（{suffix}）。" if match else evidence
    if len(after) > MAX_NUMBER_SENTENCE:
        return None
    sentence = uuid5(
        ir.article_version_id, f"{p['block_id']}:{p['byte_start']}:{p['byte_end']}"
    )
    source_end = other["byte_end"]
    source_start = other["byte_start"]
    return Edit(
        p["block_id"],
        before,
        after,
        (
            Binding(
                other["block_id"],
                str(
                    uuid5(
                        ir.article_version_id,
                        f"{other['block_id']}:{source_start}:{source_end}",
                    )
                ),
                source_start,
                source_end,
                ir.content_sha256,
                entity,
                approved["claim_id"],
                predicate,
                evidence,
                str(value),
                unit,
                (
                    str(
                        uuid5(
                            sentence, "approved_condition" if match else "approved_unit"
                        )
                    ),
                ),
                bool(re.search(r"不|未|禁止", suffix)),
                "AUTHORIZED_CURRENT_AB",
            ),
        ),
        OPS[NUMERIC] if match else UNIT_OPERATION,
    )


def from_slot(raw, ir, archive, slot, evidence):
    blocks = [
        {
            "block_id": r["block_id"],
            "type": r["block_type"],
            "byte_start": r["byte_start"],
            "byte_end": r["byte_end"],
            "frozen": r["access"] == "FROZEN",
        }
        for r in archive["blocks"]
    ]
    if slot["operation_id"] == OPS[SUMMARY] and not slot["allowed_fact_ids"]:
        return summary(raw, ir, blocks)
    if (
        slot["operation_id"] in NUMERIC_OPERATIONS
        and len(slot["allowed_fact_ids"]) == 1
    ):
        ident = slot["allowed_fact_ids"][0]
        edit = numeric(
            raw,
            ir,
            blocks,
            archive["fact_refs"][ident] | {"claim_id": ident},
            evidence[ident],
            retained_origin=slot["parameter_values"].get(
                "continuation_original_version"
            ),
        )
        return edit if edit and edit.operation_id == slot["operation_id"] else None
    return None
