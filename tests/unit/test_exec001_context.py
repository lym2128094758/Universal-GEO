from geo.experiments.context_packing import Packing, Passage, QualifierKind, Span, pack


def test_policies_check_loaded_bytes_and_distinguish_provenance():
    first = "甲乙。仅限三年。"
    fact = Span("full", 0, len(first.encode()))
    q = Span("q1", len("甲乙。".encode()), len(first.encode()), QualifierKind.SCOPE)
    passages = [
        Passage("target", first, (fact,), (q,), "target", 12),
        Passage("repost", "丙。", (Span("short", 0, 6),), role="repost"),
        Passage("sibling", "丁。", (Span("other", 0, 6),), role="same_brand"),
    ]
    assert pack(passages, 4, Packing.STRICT_PREFIX)["used"] == 0
    skipped = pack(passages, 4, Packing.SKIP_OVERSIZED)
    assert skipped["contribution"] == {
        "target_url": [],
        "source_family": ["short"],
        "brand_scope": ["other", "short"],
    }
    truncated = pack(passages, 4, Packing.TOKEN_TRUNCATION)["trace"][0]
    assert truncated["source_byte_span"] == [12, 24]
    assert truncated["complete_fact_ids"] == [] and truncated["lost_qualifier_ids"] == [
        "q1"
    ]
    assert pack(passages, 4, Packing.SENTENCE_PACKING)["trace"][0]["loaded_tokens"] == 3
