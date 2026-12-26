"""Guard independent provenance and split leakage in the real data adapters."""

from scripts.import_real117 import document, family_groups, judgment, partition, query


def test_normalized_cross_dataset_duplicates_join_before_split():
    original = document("cmrc", "1", "话题", "这是一条确认同一来源的完整陈述。", "W")
    copy = document("miracl", "2#1", "其他标题", "这是一条确认同一来源的完整陈述!", "2")
    candidate = document("miracl", "3#1", "别的来源", "这里是不同来源的竞争材料。", "3")
    q = query("miracl", "q1", "与话题有关吗？", "dev", "HUMAN_AUTHORED_SEARCH_TASK")
    groups, duplicate = family_groups([candidate, copy, original])
    assert groups[original["id"]] == groups[copy["id"]]
    assert groups[candidate["id"]] != groups[original["id"]]
    assert duplicate["exact_duplicate_records"] == 1
    rows = [
        judgment(q, copy, 1, "MIRACL_HUMAN_RELEVANCE"),
        judgment(q, candidate, 0, "MIRACL_HUMAN_RELEVANCE"),
    ]
    assert partition([q], [candidate, copy, original], rows, groups) == 0
    assert copy["group_split"] == original["group_split"] == q["group_split"]
    assert q["positive_document_ids"] == [copy["id"]]
    assert not q["is_verified_actual_user_query"]
    assert copy["article_publication_date"] is None
