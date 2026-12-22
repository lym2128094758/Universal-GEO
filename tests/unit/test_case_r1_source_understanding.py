"""Independent fictional examples for the opt-in source reader."""

from uuid import UUID

import pytest
from pydantic import ValidationError

from geo.decision.models import DecisionRequest
from geo.decision.plan_builder import block_map
from geo.document_processing.ir import parse_document
from geo.document_processing.source_understanding import understand

# Each source models a distinct article shape. Expected blocks are manually specified.
CASES = (
    (
        "museum",
        "# 馆内路线\n\n## 北展厅\n\n### 参观入口\n\n从北门刷票入场。",
        ["TITLE", "HEADING", "HEADING", "PARAGRAPH"],
    ),
    (
        "shop",
        "# 修理门店公告\n\n这句是 **普通加粗内容**，并非标题。\n\n**取件后记得保存收据。**\n\n**门店临时停业**",
        ["TITLE", "PARAGRAPH", "PARAGRAPH", "PARAGRAPH"],
    ),
    (
        "print",
        "**印刷装订指南**\n2027-03-10 09:20\n分享至\n\n双面印刷请留出装订边。\n\n**纸张选择说明**\n\n印刷前请先打样，再确认纸型和装订边。",
        ["TITLE", "METADATA", "UI_RESIDUE", "PARAGRAPH", "HEADING", "PARAGRAPH"],
    ),
    (
        "outdoors",
        "# 山地记录\n\n[image](https://example.invalid/ridge.jpg)"
        + chr(92)
        + "\n\n山脊南面观察点\n\n山间夜间降温。",
        ["TITLE", "IMAGE_LINK", "IMAGE_CAPTION", "PARAGRAPH"],
    ),
    (
        "library",
        "# 服务登记\n\n> 请依照馆内公告，不在指定区域饮食。\n\n1. 持证登记\n   - 线上补办\n2. 柜台确认",
        ["TITLE", "QUOTE", "LIST", "LIST_ITEM", "LIST_ITEM", "LIST_ITEM"],
    ),
    (
        "supply",
        "# 冷链说明\n\n服务项目：一是出库称重，记录5千克；二是途中保温，限定6℃；三是交付回签，签约后2天内归档。",
        ["TITLE", "PARAGRAPH"],
    ),
    (
        "survey",
        "社区通勤调查\n2027-04-15\n\n通勤抽样（仅统计夜班人员）覆盖30人；仅纳入签署同意的样本。",
        ["TITLE", "METADATA", "PARAGRAPH"],
    ),
    (
        "market",
        "# 货架登记\n\n青松集团与南岸公司都到了展台，它的样册未归档。",
        ["TITLE", "PARAGRAPH"],
    ),
    (
        "software",
        "# 客户端更新\n\n权限分为：只读，允许导出；编辑，允许标注；审核，允许签收。",
        ["TITLE", "PARAGRAPH"],
    ),
    (
        "water",
        "# 防洪值班\n\n发给各组的准备事项。\n\n值班人员补给安排\n\n交接完毕再离岗。",
        ["TITLE", "PARAGRAPH", "PARAGRAPH", "PARAGRAPH"],
    ),
    (
        "grocery",
        "# 食品过敏原提示\n\n本品含小麦。请按照包装保存。\n\n> 开封后请密封。",
        ["TITLE", "PARAGRAPH", "QUOTE"],
    ),
    (
        "course",
        "# 陶艺体验须知\n\n适合三类人群：初次制作的学员；仅能周末参加的上班族；需要重学拉坯的学员。",
        ["TITLE", "PARAGRAPH"],
    ),
)


def parse(body, version="wp08-ir-3"):
    return parse_document(
        body.encode(),
        "markdown",
        version_id=UUID(int=1),
        tenant_id=UUID(int=2),
        source_uri="fixture:case-r1",
        parser_version=version,
    )


def spans(node):
    if isinstance(node, dict):
        if {"byte_start", "byte_end", "text"} <= node.keys():
            yield node
        for it in node.values():
            yield from spans(it)
    if isinstance(node, list):
        for it in node:
            yield from spans(it)


@pytest.mark.parametrize(("case", "body", "expected"), CASES, ids=[r[0] for r in CASES])
def test_cross_industry_structure(case, body, expected):
    ir = parse(body)
    assert [b.block_type for b in ir.blocks] == expected
    raw = body.encode()
    for b in ir.blocks:
        assert raw[b.source_byte_start : b.source_byte_end].decode() == b.original_text
    result = understand(raw, ir)
    for s in spans(result):
        assert raw[s["byte_start"] : s["byte_end"]].decode() == s["text"]
    assert result["status"] == "OBSERVED_SOURCE_ONLY"
    if case == "supply":
        assert [i["name"]["text"] for i in result["enumerations"][0]["items"]] == [
            "出库称重",
            "途中保温",
            "交付回签",
        ]
        assert {"5千克", "6℃", "2天"} <= {q["text"] for q in result["quantities"]}
    if case == "survey":
        assert result["sample_scopes"][0]["text"] == "（仅统计夜班人员）"
    if case == "market":
        assert result["semantic_tasks"]["coreference"] == "NEEDS_SEMANTIC_MODEL"
    if case == "water":
        assert ir.blocks[2].attributes["structure_role"] == "POSSIBLE_SECTION_REVIEW"
    if case == "course":
        assert len(result["audiences"][0]["items"]) == 3


def test_prior_parser_replay_and_experimental_blocks_are_read_only():
    article = CASES[2][1].replace("\n", "\r\n")
    previous = parse(article, "wp08-ir-2")
    current = parse(article)
    assert previous == parse(article, "wp08-ir-2")
    assert not any(b.heading_level for b in previous.blocks)
    assert current.content_sha256 == previous.content_sha256
    assert all(
        b["access"] != "EDITABLE"
        for b in block_map(
            current,
            [{"block_id": str(b.block_id), "frozen": False} for b in current.blocks],
        )
    )


def test_frozen_platform_contract_still_rejects_doubao():
    args = {
        "project_id": UUID(int=1),
        "article_version_id": UUID(int=2),
        "feature_snapshot_id": UUID(int=3),
    }
    assert DecisionRequest(**args).platform_id == "deepseek"
    with pytest.raises(ValidationError, match="platform_id"):
        DecisionRequest(**args, platform_id="doubao")
