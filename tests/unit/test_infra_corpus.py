from collections import Counter

from geo.benchmark.corpus import corpus


def test_corpus_version_split_labels_and_bytes():
    manifest, articles = corpus()
    assert manifest["article_count"] == 100 and manifest["query_count"] == 500
    assert len({r["root_family_id"] for r in articles}) == 100
    assert len({r["article_type"] for r in articles}) == 10
    assert len({r["industry"] for r in articles}) == 10
    assert Counter(r["split"] for r in articles) == {
        "development": 60,
        "validation": 20,
        "sealed_candidate": 20,
    }
    for row in articles:
        assert len(row["original"]) >= 40
        raw = row["original"].encode()
        assert len({q["label"] for q in row["queries"]}) == 5
        span = row["queries"][0]["evidence"][0]
        assert (
            raw[span["byte_start"] : span["byte_end"]].decode()
            == row["source_facts"][1]
        )
        assert row["label_origin"] == "RULE_GENERATED_NEEDS_REVIEW"
    assert corpus() == (manifest, articles)
