"""Index explicitly bound mentions across paragraph, heading, FAQ and table blocks."""

from collections import defaultdict

from geo.document_processing.ir import DocumentIR
from geo.verification.fact_gate import binding, clauses

ATTRIBUTES = {
    "学费",
    "价格",
    "售价",
    "温度",
    "租金",
    "续航",
    "产地",
    "保修期",
    "适用对象",
    "住宿",
}


def indexed_mentions(ir: DocumentIR) -> dict:
    index = defaultdict(lambda: defaultdict(set))
    for block in ir.blocks:
        if block.block_type not in {
            "PARAGRAPH",
            "HEADING",
            "TITLE",
            "FAQ",
            "LIST_ITEM",
        }:
            continue
        for clause in clauses(block.normalized_text):
            if entry := binding(clause):
                subject, kind, value = entry
                # The legacy generic 限 predicate can split the compound 权限.
                # Preserve numeric/qualifier checks in the fact gate; this compound
                # does not express a standalone restriction relation in this index.
                if value and not (kind == "限" and subject.endswith("权")):
                    index[subject, kind][value].add(str(block.block_id))
    # Tables contribute only when the left header explicitly denotes the entity
    # and all other accepted columns express one known attribute each.
    table_rows = defaultdict(list)
    cells = defaultdict(list)
    for block in ir.blocks:
        if block.block_type == "TABLE_ROW":
            table_rows[block.parent_block_id].append(block)
        elif block.block_type == "TABLE_CELL":
            cells[block.parent_block_id].append(block)
    for rows in table_rows.values():
        header = [b.normalized_text for b in cells[rows[0].block_id]]
        if not header or header[0] not in {"主体", "实体", "名称", "产品", "班级"}:
            continue
        for row in rows[1:]:
            values = cells[row.block_id]
            if len(values) != len(header) or any(
                b.position_status != "EXACT" for b in values
            ):
                continue
            subject = values[0].normalized_text
            if not subject:
                continue
            for name, block in zip(header[1:], values[1:], strict=True):
                if name in ATTRIBUTES and (value := clauses(block.normalized_text)):
                    index[subject, "价格" if name == "售价" else name][
                        "，".join(value)
                    ].add(str(block.block_id))
    return index


def scan(ir: DocumentIR) -> list[dict]:
    return [
        {
            "code": "WP13_CASCADE_VALUE_CONFLICT",
            "subject": subject,
            "attribute": attribute,
            "observations": {
                value: sorted(ids) for value, ids in sorted(mentions.items())
            },
        }
        for (subject, attribute), mentions in sorted(indexed_mentions(ir).items())
        if len(mentions) > 1 and len(set().union(*mentions.values())) > 1
    ]
