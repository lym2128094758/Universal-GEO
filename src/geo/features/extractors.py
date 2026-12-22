"""Explainable WP08 feature implementations and isolated plugin execution."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property
from itertools import combinations
from math import isfinite
from time import perf_counter
from typing import Protocol
from unicodedata import normalize

from geo.document_processing.ir import Block, DocumentIR
from geo.features.manifest import manifest

QUANTITY = re.compile(
    r"(?<![A-Za-z0-9_.-])\d+(?:[.,]\d+)*(?:\s*(?:[-~–—至到])\s*\d+(?:[.,]\d+)*)?"
    r"\s*(?:万元|元|课时|小时|分钟|千克|公斤|毫米|厘米|毫秒|℃|%|％|kg|ms|mm|cm|GB|MB|Hz|W|V|mAh|分)(?![A-Za-z])",
    re.IGNORECASE,
)
YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}年|\b(?:19|20)\d{2}-\d{2}-\d{2}\b")
REFERENCE = re.compile(
    r"https?://\S+|据.+?(?:发布|报告|统计)|(?:GB/T|ISO)[ -]?\d+|来源[：:]"
)
HEDGE = re.compile(r"可能|预计|或许|据说|最好|第一品牌|深受.*喜爱|卓越|我认为")
CLAIM = re.compile(
    r"提供|包含|售价|价格|分数线|适用于|有效期|生效|采用|支持|额定|重达|共计"
)
MARKERS = re.compile(r"结论|答案|比较结果|因此建议|推荐选择|简而言之|综上")
STATES = frozenset(
    (
        "AVAILABLE",
        "MISSING",
        "UNCERTAIN",
        "NOT_APPLICABLE",
        "MODEL_UNAVAILABLE",
        "UNKNOWN",
        "ERROR",
    )
)
PRONOUN = re.compile(r"^(它|该方案|上述内容|前者|后者|这种方法|此类机构)")
STOP = frozenset(
    [
        "的",
        "了",
        "和",
        "与",
        "为",
        "是",
        "在",
        "将",
        "共",
        "及",
        "或",
        "该",
        "这",
        "有",
        "并",
        "对",
        "于",
    ]
)
LEXICON = frozenset(
    [
        "考研",
        "课程",
        "课时",
        "价格",
        "年度",
        "分数线",
        "复试",
        "机构",
        "参数",
        "评测",
        "比较",
        "技术",
        "教程",
        "白皮书",
        "直播",
        "首段",
        "支持",
        "规定",
        "学员",
        "方案",
    ]
)


@dataclass(frozen=True)
class Evaluation:
    value: object = None
    status: str = "AVAILABLE"
    reason: str | None = None
    approximate: bool = False
    references: tuple = ()


def absent(reason: str, status: str = "MISSING") -> Evaluation:
    return Evaluation(status=status, reason=reason)


@dataclass(frozen=True)
class Context:
    ir: DocumentIR
    ax: dict
    facts: tuple[dict, ...] = ()
    facts_available: bool = True
    entities: tuple[tuple[str, ...], ...] = ()
    query_terms: tuple[str, ...] = ()
    body_chunks: tuple[str, ...] = ()
    trusted_values: dict | None = None

    @cached_property
    def paragraphs(self) -> list[Block]:
        containers = {
            b.parent_block_id for b in self.ir.blocks if b.block_type == "PARAGRAPH"
        }
        return [
            b
            for b in self.ir.blocks
            if b.block_type in {"PARAGRAPH", "LIST_ITEM", "QUOTE"}
            and b.normalized_text
            and b.block_id not in containers
        ]

    @cached_property
    def sentences(self) -> list[tuple[int, Block, str]]:
        return [
            (i, block, part.strip())
            for i, block in enumerate(self.paragraphs)
            for part in re.split(r"[。！？；!?\r\n]+", block.normalized_text)
            if part.strip()
        ]

    @cached_property
    def claims(self) -> list[tuple[int, Block, str]]:
        return [
            (i, block, sentence)
            for i, block, sentence in self.sentences
            if not HEDGE.search(sentence)
            and (QUANTITY.search(sentence) or CLAIM.search(sentence))
        ]

    @cached_property
    def text(self) -> str:
        return "".join(b.normalized_text for b in self.paragraphs)


class FeaturePlugin(Protocol):
    feature_id: str
    version: str
    required_inputs: tuple[str, ...]

    def validate_inputs(self, context: Context) -> None: ...
    def extract(self, context: Context) -> Evaluation: ...
    def validate_output(self, answer: Evaluation, definition: dict) -> None: ...
    def explain(self, answer: Evaluation) -> str: ...


@dataclass(frozen=True)
class Rule:
    feature_id: str
    fn: Callable[[Context], Evaluation]
    version: str = "wp08-1"
    required_inputs: tuple[str, ...] = ("document_ir",)

    def validate_inputs(self, context: Context) -> None:
        if not context.ir.content_sha256:
            raise ValueError("Document provenance missing.")

    def extract(self, context: Context) -> Evaluation:
        return self.fn(context)

    def validate_output(self, answer: Evaluation, definition: dict) -> None:
        value = answer.value
        if answer.status not in STATES:
            raise ValueError("Invalid feature availability.")
        if answer.status != "AVAILABLE":
            if value is not None or not answer.reason:
                raise ValueError("A missing feature requires null and a reason.")
            return
        dtype = definition["data_type"]
        if dtype == "categorical":
            if value not in definition["categories"]:
                raise ValueError("Invalid category.")
        elif dtype == "vector":
            if (
                not isinstance(value, dict)
                or set(value) != set(definition["components"])
                or not all(
                    isinstance(item, int | float) and isfinite(item)
                    for item in value.values()
                )
            ):
                raise ValueError("Invalid evidence vector.")
        elif (
            not isinstance(value, int | float)
            or isinstance(value, bool)
            or not isfinite(value)
        ):
            raise ValueError("A numeric feature must be finite.")
        elif (
            dtype == "binary"
            and value not in {0, 1}
            or dtype == "number"
            and not (
                -1 <= value <= 1
                if self.feature_id == "F_ART_01"
                else 0 <= value
                if self.feature_id in {"F_ART_05", "F_ART_06"}
                else 0 <= value <= 1
            )
        ):
            raise ValueError("Feature score is outside its frozen domain.")

    def explain(self, answer: Evaluation) -> str:
        return answer.reason or self.fn.__name__


def approx(value: object, details: tuple = ()) -> Evaluation:
    return Evaluation(value, approximate=True, references=details)


def trusted_or_missing(ctx: Context, name: str, reason: str, status: str) -> Evaluation:
    injected = (ctx.trusted_values or {}).get(name)
    return injected if isinstance(injected, Evaluation) else absent(reason, status)


def genre(ctx: Context) -> Evaluation:
    text = " ".join(b.normalized_text for b in ctx.ir.blocks)
    groups = {
        "评测": "评测|对比|实测",
        "教程": "教程|步骤|如何使用",
        "白皮书": "白皮书",
        "参数页": "参数|规格",
        "新闻": "新闻|报道|公告",
        "问答": "问答|常见问题|FAQ",
    }
    matched = {
        name: len(re.findall(pattern, text, re.IGNORECASE))
        for name, pattern in groups.items()
    }
    high = max(matched.values())
    names = [name for name, count in matched.items() if count == high]
    return (
        approx(names[0], ({"signals": matched},))
        if high and len(names) == 1
        else absent("体裁信号不足或并列")
    )


def fold(value: str) -> str:
    return normalize("NFKC", value).casefold()


def entity_coverage(ctx: Context) -> Evaluation:
    if not ctx.entities:
        return absent("缺少审核的实体词典")
    headings = [
        b.normalized_text
        for b in ctx.ir.blocks
        if b.block_type == "TITLE" or b.heading_level == 1
    ]
    first = fold(
        " ".join([*headings, *(b.normalized_text for b in ctx.paragraphs[:1])])
    )
    hits = [
        aliases[0]
        for aliases in ctx.entities
        if any(fold(alias) in first for alias in aliases if alias.strip())
    ]
    return approx(len(hits) / len(ctx.entities), ({"matched": hits},))


def info_density(ctx: Context) -> Evaluation:
    text = fold(ctx.text)
    if not text:
        return absent("没有正文")
    terms = set()
    for run in re.findall(r"[\u3400-\u9fff]+|[a-z]+", text):
        while run:
            word = next(
                (run[:n] for n in (4, 3, 2) if run[:n] in LEXICON),
                run[0] if "\u3400" <= run[0] <= "\u9fff" else run,
            )
            run = run[len(word) :]
            if word not in STOP:
                terms.add(word)
    return approx(
        len(terms) / len(text),
        (
            {
                "tokenizer": "wp08-dict-v1",
                "unique_terms": len(terms),
                "characters": len(text),
            },
        ),
    )


def density(ctx: Context, *, quantities: bool) -> Evaluation:
    text = ctx.text
    if not text:
        return absent("没有正文")
    locators = (
        tuple(
            {"block_id": str(block.block_id), "text": match.group()}
            for block in ctx.paragraphs
            for match in QUANTITY.finditer(block.normalized_text)
        )
        if quantities
        else tuple(
            {"block_id": str(block.block_id), "statement": sentence}
            for _, block, sentence in ctx.claims
        )
    )
    return approx(1000 * len(locators) / len(text), locators)


def authority(ctx: Context) -> Evaluation:
    if not ctx.claims:
        return absent("未识别关键声明", "NOT_APPLICABLE")
    annotated = [
        sentence for _, _, sentence in ctx.claims if REFERENCE.search(sentence)
    ]
    if not annotated:
        return approx(0, ({"labeled_claims": 0},))
    if not ctx.facts_available:
        return absent("出处等级暂不可核实")
    matches = [
        [
            row
            for row in ctx.facts
            if row["source_tier"] in {"A", "B"}
            and fold(row["evidence_text"]).rstrip("。") in fold(sentence)
            and row.get("origin_ref")
            and fold(row["origin_ref"]) in fold(sentence)
        ]
        for sentence in annotated
    ]
    if not all(matches):
        return absent("存在显式出处，但无批准的 A/B 映射")
    refs = tuple(
        {
            "claim_id": str(row["claim_id"]),
            "article_version_id": str(row["article_version_id"]),
            "source_uri": row["raw_object_uri"],
            "match": "approved_attribution",
        }
        for rows in matches
        for row in rows
    )
    return approx(len(matches) / len(ctx.claims), refs)


def lead(ctx: Context) -> Evaluation:
    if not ctx.paragraphs:
        return absent("没有可定位的首段")
    first = ctx.paragraphs[0]
    excerpt = first.normalized_text[:250]
    score = int(
        bool(
            MARKERS.search(excerpt)
            and (QUANTITY.search(excerpt) or CLAIM.search(excerpt))
            and not HEDGE.search(excerpt)
        )
    )
    return approx(score, ({"block_id": str(first.block_id), "window": 250},))


def fragmentation(ctx: Context) -> Evaluation:
    if not ctx.entities or not ctx.sentences:
        return absent("缺少可关联的实体或句子")
    sentences = ctx.sentences
    spreads = []
    for aliases in ctx.entities:
        positions = [
            (i, paragraph)
            for i, (paragraph, _, sentence) in enumerate(sentences)
            if any(fold(alias) in fold(sentence) for alias in aliases)
            and (
                QUANTITY.search(sentence)
                or REFERENCE.search(sentence)
                or re.search(r"如果|仅|需|适用", sentence)
            )
        ]
        if len(positions) > 1:
            distance = (
                positions[-1][0] - positions[0][0]
                if positions[0][1] != positions[-1][1]
                else 0
            )
            spreads.append(distance)
    if not spreads:
        return absent("同实体数值、条件与出处关联不足")
    return approx(
        max(spreads) / max(1, len(sentences) - 1),
        ({"maximum_sentence_distance": max(spreads)},),
    )


def hierarchy(ctx: Context) -> Evaluation:
    headings = [b for b in ctx.ir.blocks if b.heading_level is not None]
    if not headings:
        return approx(0)
    previous = 0
    good = 0
    for block in headings:
        level = block.heading_level or 0
        good += int(bool(block.normalized_text) and level <= previous + 1)
        previous = level
    structural = good / len(headings)
    if not ctx.query_terms:
        return approx(
            structural, ({"method": "structure_only", "query_coverage": None},)
        )
    covered = sum(
        any(fold(term) in fold(b.normalized_text) for term in ctx.query_terms)
        for b in headings
    )
    return approx(
        (structural + covered / len(headings)) / 2,
        ({"query_coverage": covered / len(headings)},),
    )


def tables(ctx: Context) -> Evaluation:
    cells = [b for b in ctx.ir.blocks if b.block_type == "TABLE_CELL"]
    if not cells:
        return approx(
            0,
            (
                {
                    "tables": sum(b.block_type == "TABLE" for b in ctx.ir.blocks),
                    "data_cells": 0,
                    "numeric_cells": 0,
                },
            ),
        )
    if any(
        b.attributes.get(key) not in {None, "1"}
        for b in cells
        for key in ("rowspan", "colspan")
    ):
        return absent("合并单元格需要人工核对")
    data = [b for b in cells if not b.attributes.get("header")]
    if not data:
        return absent("表格无数据行")
    row_sizes = {
        row.block_id: sum(cell.parent_block_id == row.block_id for cell in cells)
        for row in ctx.ir.blocks
        if row.block_type == "TABLE_ROW"
    }
    groups = {}
    for row in (b for b in ctx.ir.blocks if b.block_type == "TABLE_ROW"):
        groups.setdefault(row.parent_block_id, []).append(row_sizes[row.block_id])
    numeric_cells = sum(bool(QUANTITY.search(b.normalized_text)) for b in data)
    return approx(
        numeric_cells / len(data),
        (
            {
                "header_cells": len(cells) - len(data),
                "data_cells": len(data),
                "numeric_cells": numeric_cells,
                "ragged_tables": sum(
                    len(set(widths)) > 1 for widths in groups.values()
                ),
                "empty_cells": sum(not cell.normalized_text for cell in data),
            },
        ),
    )


def faq(ctx: Context) -> Evaluation:
    return approx(
        int(
            any(
                b.block_type == "FAQ"
                or re.search(
                    r"^\s*(?:Q\s*[:：]|问[:：])", b.normalized_text, re.IGNORECASE
                )
                for b in ctx.ir.blocks
            )
        )
    )


def temporal(ctx: Context) -> Evaluation:
    eligible = [chunk for chunk in ctx.body_chunks if QUANTITY.search(chunk)]
    if not eligible:
        return absent("没有含时效候选数值的切片", "NOT_APPLICABLE")
    return approx(sum(bool(YEAR.search(chunk)) for chunk in eligible) / len(eligible))


def redundancy(ctx: Context) -> Evaluation:
    paragraphs = [fold(b.normalized_text) for b in ctx.paragraphs]
    if len(paragraphs) > 300:
        return absent("段落对比较超过本地计算上限")
    if len(paragraphs) < 2:
        return approx(0)
    grams = [
        {paragraph[i : i + 3] for i in range(max(1, len(paragraph) - 2))}
        for paragraph in paragraphs
    ]
    scores = [len(a & b) / len(a | b) for a, b in combinations(grams, 2) if a or b]
    return approx(
        sum(scores) / len(scores) if scores else 0, ({"dom_template_noise": None},)
    )


def standalone(ctx: Context) -> Evaluation:
    paragraphs = ctx.paragraphs
    if not paragraphs:
        return absent("没有正文段")
    disconnected = [
        str(block.block_id)
        for block in paragraphs
        if PRONOUN.search(block.normalized_text)
        and not any(
            fold(alias) in fold(block.normalized_text)
            for aliases in ctx.entities
            for alias in aliases
        )
    ]
    return approx(
        (len(paragraphs) - len(disconnected)) / len(paragraphs), tuple(disconnected)
    )


def supported(ctx: Context) -> Evaluation:
    if not ctx.claims:
        return absent("没有规则识别的客观声明", "NOT_APPLICABLE")
    if not ctx.facts_available:
        return absent("当前环境没有已授权事实输入")
    references = []
    count = 0
    for _, block, sentence in ctx.claims:
        matches = [
            fact
            for fact in ctx.facts
            if fold(fact["evidence_text"]).strip("。；！？ ") == fold(sentence)
        ]
        if not matches:
            continue
        values = {}
        for fact in matches:
            key = (fact["entity_key"], fact["numeric_payload"].get("attribute"))
            values.setdefault(key, set()).add(
                repr(fact["numeric_payload"].get("value"))
            )
        if any(len(item) > 1 for item in values.values()):
            return absent("同句命中矛盾的已审核事实", "UNCERTAIN")
        count += 1
        references.extend(
            {
                "claim_id": str(fact["claim_id"]),
                "source_uri": fact["raw_object_uri"],
                "article_version_id": str(fact["article_version_id"]),
                "evidence_text": fact["evidence_text"],
                "evidence_start": fact["evidence_start"],
                "block_id": str(block.block_id),
                "match": "exact_statement",
            }
            for fact in matches
        )
    return approx(count / len(ctx.claims), tuple(references))


RULES = (
    lambda c: trusted_or_missing(
        c, "F_ART_01", "缺冻结 gte 行业原型或模型", "MODEL_UNAVAILABLE"
    ),
    genre,
    entity_coverage,
    info_density,
    lambda c: density(c, quantities=False),
    lambda c: density(c, quantities=True),
    authority,
    lead,
    fragmentation,
    hierarchy,
    tables,
    faq,
    temporal,
    redundancy,
    standalone,
    supported,
    lambda c: trusted_or_missing(
        c, "F_QRY_01", "缺受信查询、候选排名与真实向量空间", "MISSING"
    ),
    lambda c: trusted_or_missing(
        c, "F_QRY_02", "缺真实 BGE 重排和 Fan-Out 结果", "MODEL_UNAVAILABLE"
    ),
    lambda c: (
        Evaluation(c.ax["flag"])
        if c.ax["flag"] is not None
        else absent("网页观测不足", c.ax["status"])
    ),
    lambda c: trusted_or_missing(
        c, "F_EV_DIR", "缺策略上下文和 PIT 实验证据", "MISSING"
    ),
)
PLUGINS = {
    spec["feature_id"]: Rule(spec["feature_id"], fn)
    for spec, fn in zip(manifest()["features"], RULES, strict=True)
}


def extract_features(
    context: Context, plugins: dict[str, FeaturePlugin] | None = None
) -> dict:
    selected = PLUGINS if plugins is None else plugins
    result = {}
    for spec in manifest()["features"]:
        key = spec["feature_id"]
        plugin = selected.get(key)
        start = perf_counter()
        try:
            if plugin is None or plugin.feature_id != key:
                raise ValueError("Feature plugin is not registered.")
            plugin.validate_inputs(context)
            answer = plugin.extract(context)
            plugin.validate_output(answer, spec)
            method = plugin.explain(answer)
            json.dumps((answer.value, answer.references, method), allow_nan=False)
        except Exception:  # noqa: BLE001 - each plug-in is independently degradable.
            answer = absent("特征插件执行或输出校验失败", "ERROR")
            method = "plugin_error"
        result[key] = {
            "value": answer.value,
            "status": answer.status,
            "reason": answer.reason,
            "approximate": answer.approximate,
            "references": answer.references,
            "method": method,
            "extractor_version": plugin.version
            if plugin
            else spec["extractor_version"],
            "elapsed_ms": round((perf_counter() - start) * 1000, 3),
            "data_source": spec["data_source"],
            "model": spec["model_dependency"],
        }
    return result
