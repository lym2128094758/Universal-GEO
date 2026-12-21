from hashlib import sha256

import pytest

from geo.document_processing.knowledge_chunking import ChunkPolicy, slice_document


def test_unicode_sections_fences_and_hashes_are_deterministic() -> None:
    policy = ChunkPolicy(
        chunk_size=32, chunk_overlap=5, min_chunk_size=10, max_chunk_size=60
    )
    fence = "```python\nprint('保留')\n```"
    source = "# 一级\n" + "鸡🐱字" * 31 + "\n" + fence + "\n## 二级\n收尾"
    chunks = slice_document(source, policy)
    assert chunks == slice_document(source, policy)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert any(c.section_title == "一级" and c.chunk_text == fence for c in chunks)
    assert chunks[-1].section_title == "二级"
    assert all(
        len(c.chunk_text) <= 60
        and c.chunk_sha256 == sha256(c.chunk_text.encode()).hexdigest()
        for c in chunks
    )
    assert policy.version != ChunkPolicy().version


def test_unclosed_and_oversized_markdown_fences_fail_closed() -> None:
    with pytest.raises(ValueError, match="unterminated"):
        slice_document("```js\nx", ChunkPolicy())
    with pytest.raises(ValueError, match="maximum"):
        slice_document("```\n" + "长" * 80 + "\n```", ChunkPolicy(24, 2, 5, 40))
