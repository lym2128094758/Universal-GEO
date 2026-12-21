from uuid import uuid4

import pytest

from geo.application.article_import import prepare_article
from geo.application.content_models import ArticleImport
from geo.document_processing.knowledge_chunking import ChunkPolicy, slice_document


def test_table_stays_whole_and_has_heading_breadcrumb():
    data = "# 一级\n## 明细\n| 型号 | 分数 |\n| --- | --- |\n| GEO-120 | 420 |"
    chunks = slice_document(data, ChunkPolicy(24, 2, 5, 80))
    table = chunks[-1]
    assert table.heading_breadcrumb == "一级 / 明细"
    assert "| 型号 | 分数 |" in table.chunk_text and "GEO-120 | 420" in table.chunk_text
    with pytest.raises(ValueError, match="table exceeds"):
        slice_document(data, ChunkPolicy(15, 2, 4, 20))


def test_simple_html_table_preserves_columns():
    upload = ArticleImport(
        project_id=uuid4(),
        title="表格",
        input_format="html",
        content="<h2>课时</h2><table><tr><th>课程</th><th>课时</th></tr><tr><td>数学</td><td>120</td></tr></table>",
    )
    text = prepare_article(upload, structure_tables=True).content_markdown
    result = slice_document(text, ChunkPolicy())[-1]
    assert result.heading_breadcrumb == "课时"
    assert result.chunk_text == "| 课程 | 课时 |\n| --- | --- |\n| 数学 | 120 |"
