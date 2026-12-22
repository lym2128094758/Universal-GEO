"""Natural Markdown and fail-closed heading preview regression."""

from uuid import UUID

import pytest

from geo.application.content_errors import ContentError
from geo.decision.plan_builder import block_map
from geo.document_processing.ir import parse_document
from geo.generation.source_preserving import preview_heading

ARTICLE = "# 山地观测记录\n\n记录适用于晴天。\n\n#### 阴坡测量\n\n观测点温度为12℃，雨天停测。\n"


def run(body, *, frozen=False, budget=5, replacement_source=None):
    raw = body.encode()
    ir = parse_document(
        raw,
        "markdown",
        version_id=UUID(int=1),
        tenant_id=UUID(int=2),
        source_uri="fixture:hill",
    )
    blocks = block_map(
        ir,
        [
            {"block_id": str(b.block_id), "frozen": frozen and b.heading_level == 4}
            for b in ir.blocks
        ],
    )
    return preview_heading(replacement_source or raw, ir, blocks, budget)


def test_natural_heading_repair_changes_only_markers():
    result = run(ARTICLE)
    patch = result["patch"]
    original = ARTICLE.encode()
    candidate = result["candidate"].encode()
    a, b = patch["original_byte_start"], patch["original_byte_end"]
    assert candidate == original[:a] + patch["after"].encode() + original[b:]
    assert (
        original
        == candidate[:a]
        + patch["before"].encode()
        + candidate[a + len(patch["after"].encode()) :]
    )
    assert result == run(ARTICLE)
    assert "-#### 阴坡测量" in result["diff"] and "+## 阴坡测量" in result["diff"]
    assert "12℃，雨天停测" in result["candidate"]
    assert not result["publication_eligible"]


@pytest.mark.parametrize(
    ("body", "options", "code"),
    [
        (ARTICLE.replace("####", "##"), {}, "ERR_PREVIEW_TARGET_AMBIGUOUS"),
        (ARTICLE + "\n## 另一节\n", {}, "ERR_PREVIEW_TARGET_AMBIGUOUS"),
        (ARTICLE, {"frozen": True}, "ERR_GENERATION_TARGET_PROTECTED"),
        (ARTICLE, {"budget": 1}, "ERR_PREVIEW_BUDGET"),
        (ARTICLE, {"replacement_source": b"changed"}, "ERR_GENERATION_SOURCE_STALE"),
    ],
)
def test_heading_preview_refuses_unsupported_edits(body, options, code):
    with pytest.raises(ContentError) as error:
        run(body, **options)
    assert error.value.code == code
