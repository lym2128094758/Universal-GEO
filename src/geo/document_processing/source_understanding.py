"""Closed, read-only extraction. Outputs describe text, never approved facts."""

import re
from dataclasses import dataclass
from hashlib import sha256

from geo.document_processing.ir import DocumentIR

VERSION = "source-understanding-1"
SENTENCE = re.compile(r"[^。！？\r\n]+")
ORDINAL = re.compile(r"(?:^|[：:；;])\s*([一二三四五六七八九十])是\s*")
AUDIENCE = re.compile(r"(?:适合|适配|适用于|面向)[^：:；;。]{0,25}[：:]")
SAMPLE = re.compile(
    r"[（(](?:仅统计|仅限|样本为|只包括|统计范围)[^）)；;]*[）)]|(?:样本范围|统计范围|统计对象)[：:][^；;。]+"
)
ATTRIBUTION = re.compile(
    r"(?:据(?:介绍|报道|统计)|[^，：:；;。]{2,32}(?:介绍|解释|表示|解读|发布于))"
)
ENTITY = re.compile(
    r"[\u3400-\u9fffA-Za-z0-9]{2,28}(?:有限公司|研究院|服务中心|协会|大学|集团|公司|品牌)"
)
TIME = re.compile(
    r"\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[ T]\d{2}:\d{2})?|\d{4}年(?:\d{1,2}月(?:\d{1,2}日)?)?|\d{1,2}月\d{1,2}日(?:至\d{1,2}日)?|\d{1,2}月|(?:报名|开课|签约|交付|用药|预约)(?:前|后)?\d+(?:小时|分钟|天|日)内?"
)
QUANTITY = re.compile(
    r"(?<![A-Za-z0-9.])\d+(?:\.\d+)?\s*(?:个百分点|万人|万册|万分钟|万道|小时|分钟|千克|公里|万元|毫升|元|%|％|℃|kg|GB|人|册|位|次|名|台|本|套|道|天|轮|阶段|个|岁|年)"
)
CONDITION = re.compile(
    r"(?:仅|若|如果|除非|须|必须|限于|适用于|以[^，；。]{1,24}为准|不含)[^，；;。]*"
)


@dataclass(frozen=True)
class SpanIndex:
    source: str
    offsets: list[int]

    def evidence(self, a: int, b: int, block_id: str) -> dict:
        return {
            "block_id": block_id,
            "start": a,
            "end": b,
            "byte_start": self.offsets[a],
            "byte_end": self.offsets[b],
            "text": self.source[a:b],
        }


def _items(value: str, origin: int, block: str, index: SpanIndex) -> list[dict]:
    marks = list(ORDINAL.finditer(value))
    if (
        len(marks) < 2
        or "".join(m[1] for m in marks) != "一二三四五六七八九十"[: len(marks)]
    ):
        return []
    items = []
    for n, mark in enumerate(marks):
        end = marks[n + 1].start() if n + 1 < len(marks) else len(value)
        item = value[mark.end() : end].rstrip()
        if not item:
            return []
        name = re.split(r"[，,：:]", item, maxsplit=1)[0]
        if len(name) > 45:
            return []
        items.append(
            {
                "ordinal": n + 1,
                "name": index.evidence(
                    origin + mark.end(), origin + mark.end() + len(name), block
                ),
                "explanation": index.evidence(
                    origin + mark.end(), origin + mark.end() + len(item), block
                ),
            }
        )
    return items


def _delimited(
    value: str, origin: int, block: str, index: SpanIndex, begin: int
) -> list[dict]:
    results = []
    for m in re.finditer(r"[^；;]+", value[begin:]):
        text = m[0].strip()
        if text:
            start = origin + begin + m.start() + len(m[0]) - len(m[0].lstrip())
            results.append(index.evidence(start, start + len(text), block))
    return results if len(results) > 1 else []


def understand(raw: bytes, ir: DocumentIR) -> dict:
    if sha256(raw).hexdigest() != ir.content_sha256:
        raise ValueError("Understanding requires the bound original bytes.")
    source = raw.decode()
    positions = [0]
    for c in source:
        positions.append(positions[-1] + len(c.encode()))
    index = SpanIndex(source, positions)
    result = {
        key: []
        for key in (
            "headings",
            "images",
            "publication_candidates",
            "entities",
            "time",
            "quantities",
            "conditions",
            "attributions",
            "sample_scopes",
            "enumerations",
            "audiences",
        )
    }
    for b in ir.blocks:
        if b.source_start is None or b.source_end is None:
            continue
        block = str(b.block_id)
        span = index.evidence(b.source_start, b.source_end, block)
        if b.heading_level is not None:
            result["headings"].append(
                span
                | {
                    "level": b.heading_level,
                    "label": b.normalized_text,
                    "parent_block_id": str(b.parent_block_id)
                    if b.parent_block_id
                    else None,
                }
            )
        if b.block_type in {"IMAGE_LINK", "IMAGE_CAPTION"}:
            result["images"].append(
                span | {"type": b.block_type, "attributes": b.attributes}
            )
        if b.block_type == "METADATA":
            result["publication_candidates"].append(span)
        if b.block_type not in {"PARAGRAPH", "LIST_ITEM"}:
            continue
        for m in SENTENCE.finditer(span["text"]):
            orig = b.source_start + m.start()

            # Keep a reference to the containing sentence without duplicating it
            # for every numeric token in a long source paragraph.
            clause = {
                "block_id": block,
                "start": orig,
                "end": orig + len(m[0]),
                "byte_start": index.offsets[orig],
                "byte_end": index.offsets[orig + len(m[0])],
            }
            for key, pattern in (
                ("entities", ENTITY),
                ("time", TIME),
                ("quantities", QUANTITY),
                ("conditions", CONDITION),
                ("attributions", ATTRIBUTION),
                ("sample_scopes", SAMPLE),
            ):
                for hit in pattern.finditer(m[0]):
                    result[key].append(
                        index.evidence(orig + hit.start(), orig + hit.end(), block)
                        | {"context": clause, "binding": "SENTENCE_ONLY_UNVERIFIED"}
                    )
            if group := _items(m[0], orig, block, index):
                result["enumerations"].append(
                    {"form": "CONTIGUOUS_ORDINAL", "items": group, "context": clause}
                )
            elif (colon := re.search(r"[：:]", m[0])) and (
                parts := _delimited(m[0], orig, block, index, colon.end())
            ):
                result["enumerations"].append(
                    {"form": "COLON_SEMICOLON", "items": parts, "context": clause}
                )
            if audience := AUDIENCE.search(m[0]):
                parts = _delimited(m[0], orig, block, index, audience.end())
                if parts:
                    result["audiences"].append(
                        {
                            "items": parts,
                            "context": clause,
                            "binding": "EXPLICIT_AUDIENCE_MARKER",
                        }
                    )
    return result | {
        "version": VERSION,
        "status": "OBSERVED_SOURCE_ONLY",
        "source_sha256": ir.content_sha256,
        "semantic_tasks": {
            "coreference": "NEEDS_SEMANTIC_MODEL",
            "entity_resolution": "NEEDS_SEMANTIC_MODEL",
            "numeric_subject_relation": "NEEDS_SEMANTIC_MODEL",
            "implicit_audience": "NEEDS_SEMANTIC_MODEL",
            "claim_verification": "NOT_RUN",
        },
    }
