from uuid import uuid4

from geo.application.hybrid_retrieval import bm25, tokenize


def test_bm25_prefers_rare_chinese_term_and_preserves_identifiers():
    first, second = uuid4(), uuid4()
    docs = {first: "考研复试 GE-2026 120课时 政策编号 P-101", second: "考研 入学"}
    scores = bm25("复试 GE-2026 120", docs, k1=1.2, b=0.75)
    assert list(scores) == [first]
    assert {"考研", "复试", "ge-2026", "120", "p-101"} <= set(tokenize(docs[first]))
