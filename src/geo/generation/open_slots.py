"""Versioned, closed-book operation recipes for the isolated R1 profile."""

import re
from dataclasses import dataclass

MODE = "SOURCE_OPEN_R1"
PROFILE = "geo-model-002-r1-open-v1"
VERSION = "1.0.0"
CONCLUSION = re.compile(
    r"(?m)(?:^|[。！？]\s*)(?:结论|办理结论|执行结论|选用结论)[：:]"
)
GENRES = re.compile(r"(?:合同|官方公告|法定声明|资质证书|免责声明)")
PRONOUN = re.compile(r"^(?:它|其|这款|该设备|该工具|该系统|该服务|该主体|上述)")
GENERIC_HEADING = re.compile(
    r"^(?:简介|说明|情况说明|有关事项|其他|补充材料|资料|概览|使用说明)$"
)
URL = re.compile(r"(?:https?://|www\.|mailto:|ftp:)\S+", re.IGNORECASE)
CONTROL = re.compile(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]")


@dataclass(frozen=True)
class Recipe:
    operation: str
    types: tuple[str, ...]
    kind: str
    instruction: str
    fact_type: str | None = None

    @property
    def action(self):
        return "insert_after" if self.kind == "insert_after" else "replace"


PARAGRAPHS = ("PARAGRAPH",)
HEADINGS = ("TITLE", "HEADING")
RECIPES = {
    "STR_CORE_0001": Recipe(
        "OP_01A",
        PARAGRAPHS,
        "lead_replace",
        "将已存在的核心结论及全部限定写入首段，保留首段原有信息。",
    ),
    "STR_CORE_0002": Recipe(
        "OP_02B",
        (*HEADINGS, *PARAGRAPHS),
        "insert_after",
        "插入以摘要：起始的短摘要，只概括正文能支持的内容。",
    ),
    "STR_CORE_0003": Recipe(
        "OP_03B",
        PARAGRAPHS,
        "insert_after",
        "追加单段问答，问句对应查询缺口，使用已批准的答案证据。",
        "verified_qa_fact",
    ),
    "STR_CORE_0009": Recipe(
        "OP_09C",
        HEADINGS,
        "heading_replace",
        "沿用 Markdown 标题级别，使用已在正文出现的准确实体名称自然对齐查询。",
    ),
    "STR_CORE_0010": Recipe(
        "OP_10A",
        PARAGRAPHS,
        "replace",
        "用上下文可唯一证实的主体替换含混指代，使该段可独立被引用。",
    ),
    "STR_CORE_0011": Recipe(
        "OP_11B",
        HEADINGS,
        "heading_replace",
        "按相邻正文实际问题重写标题，保留现有 Markdown 级别和标题关系。",
    ),
    "STR_CORE_0013": Recipe(
        "OP_13B",
        PARAGRAPHS,
        "insert_after",
        "接续正文插入经授权的量化事实和限定，所有数值须与证据一致。",
        "tier_AB_unique_fact",
    ),
    "STR_CORE_0014": Recipe(
        "OP_14A",
        PARAGRAPHS,
        "insert_after",
        "独立表达已有授权的适用对象、条件或不适用边界，保留例外。",
        "boundary_spec",
    ),
    "STR_CORE_0015": Recipe(
        "OP_15C",
        PARAGRAPHS,
        "replace",
        "按批准术语表统一此段的异名并保持事实及歧义边界。",
        "terminology_glossary",
    ),
}
BY_OPERATION = {recipe.operation: strategy for strategy, recipe in RECIPES.items()}


def target_for(strategy, blocks, raw, fact=None):
    recipe = RECIPES[strategy]
    rows = [
        (item, raw[item["byte_start"] : item["byte_end"]].decode())
        for item in blocks
        if item["type"] in recipe.types
        and not item["frozen"]
        and (recipe.action == "insert_after" or not item.get("r1_parent_of_freeze"))
        and item["byte_start"] is not None
        and 6 <= item["byte_end"] - item["byte_start"] <= 3600
    ]
    if strategy == "STR_CORE_0001":
        lead = next((block for block in blocks if block["type"] == "PARAGRAPH"), None)
        rows = [(row, body) for row, body in rows if row == lead]
    elif strategy == "STR_CORE_0002":
        titles = [(row, body) for row, body in rows if row["type"] == "TITLE"]
        rows = titles or rows
    elif strategy == "STR_CORE_0009":
        rows = [(row, body) for row, body in rows if row["type"] == "TITLE"] or rows[:1]
    elif strategy == "STR_CORE_0010":
        rows = [(row, body) for row, body in rows if PRONOUN.match(body)]
    elif strategy == "STR_CORE_0011":
        entity_target = target_for("STR_CORE_0009", blocks, raw)
        rows = [
            (row, body)
            for row, body in rows
            if row["type"] == "HEADING"
            and row != entity_target
            and GENERIC_HEADING.fullmatch(body.lstrip("# ").strip())
        ]
    elif strategy == "STR_CORE_0003":
        # The reviewed question belongs to the whole article. Its appendix can
        # anchor after the final safe paragraph rather than collide with OP_13B.
        rows.reverse()
    elif fact:
        entity = fact["entity_key"]
        payload = fact["numeric_payload"]["value"]
        term = payload.get("alias", "") if isinstance(payload, dict) else ""
        rows = [(row, body) for row, body in rows if (term or entity) in body]
    return rows[0][0] if rows else None


def structural_ok(recipe, before, after):
    if not after.strip() or CONTROL.search(after) or len(after) > 8192:
        return False
    if not set(URL.findall(after)) <= set(URL.findall(before)):
        return False
    if recipe.kind == "heading_replace":
        old = re.match(r"^#{1,6}[ \t]+", before)
        new = re.match(r"^#{1,6}[ \t]+", after)
        return bool(
            old and new and old[0] == new[0] and not re.search(r"[<>\[\]|]", after)
        )
    if after.lstrip().startswith(("#", "|", ">", chr(96), "<", "- ", "* ", "+ ")):
        return False
    if recipe.operation == "OP_02B":
        return after.startswith(("摘要：", "摘要:"))
    if recipe.operation == "OP_03B":
        return bool(re.fullmatch(r"问[：:].+[？?]\s*答[：:].+", after))
    return True
