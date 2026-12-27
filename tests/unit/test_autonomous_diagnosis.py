import pytest

from geo.document_processing.studio_layout import structure
from geo.studio.article import parse_snapshot
from geo.studio.article_types import article_types
from geo.studio.query_evidence import evidence_matches, understand


@pytest.mark.parametrize("fmt", ["markdown", "text", "html"])
def test_source_layout_anchors_each_offset_in_bytes_and_codepoints(fmt):
    text = "# 设置\r\n\r\n😀帮助用户查看技术参数。\r\n\r\n> 来源说明：配置手册。"
    if fmt == "html":
        text = "<h1>设置</h1><p>😀帮助用户查看技术参数。</p>"
    parsed = parse_snapshot(text, fmt)
    result = structure(text, parsed)
    assert result["blocks"]
    for row in result["blocks"] + result["sentences"]:
        if row["bytes"] and row["codepoints"]:
            a, b = row["bytes"]
            i, j = row["codepoints"]
            assert text.encode()[a:b].decode() == text[i:j]
    with pytest.raises(ValueError, match="different source"):
        structure(text + "尾段", parsed)


def test_multilabel_and_query_evidence_are_provenance_bounded():
    text = "# 产品对比与技术参数\n\n两款设备的额定功率分别为 120瓦和150瓦。\n\n甲设备不支持本地网络。"
    layout = structure(text, parse_snapshot(text))
    types = article_types(text, layout)
    assert {"PRODUCT_COMPARISON", "PARAMETER_SPECIFICATION"} <= {
        row["type"] for row in types["supported_types"]
    }
    request = understand(
        "两款设备的额定功率分别是多少？甲设备支持本地网络吗？", "HUMAN_WRITTEN"
    )
    assert len(request["subquestions"]) == 2
    result = evidence_matches(text, layout, request)
    assert result["supporting_anchors"]
    assert result["opposing_cues"]
    assert result["verified_complete"] is None and result["verified_conflict"] is None
