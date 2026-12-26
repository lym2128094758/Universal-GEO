"""Validate frozen scenario identity, independent partitions and evidence offsets."""

import json
from collections import Counter

from scripts.build_corpus098 import ROOT, freeze, sha


def test_frozen_corpus_reproduces_by_family_template_and_exact_evidence():
    payload, generated = freeze()
    manifest = json.loads(
        (ROOT / "research/corpus/manifest-build098.json").read_text(encoding="utf8")
    )
    assert generated == manifest
    assert generated["record_sha256"] == sha(payload)
    assert generated["records"] == 120 and generated["queries"] == 1080
    assert generated["partition_counts"] == {"train": 42, "dev": 30, "test": 48}
    assert set(generated["industry_counts"].values()) == {20}
    assert generated["profiles"]["extended_guide"] == 12
    assert generated["max_distinct_article_han_8gram_jaccard"] < 0.30
    records = [json.loads(line) for line in payload.splitlines()]
    assert len({record["family"] for record in records}) == 120
    assert len({record["topic"] for record in records}) == 120
    assert sum(record["han_characters"] > 10000 for record in records) == 6
    assert (
        sum(
            record["layout_controls"]["complete_compact_reference"]
            for record in records
        )
        == 12
    )
    groups = {
        part: {r["template"] for r in records if r["partition"] == part}
        for part in ("train", "dev", "test")
    }
    assert len(set.union(*groups.values())) == sum(map(len, groups.values()))
    for record in records:
        article = record["article"]
        encoded = article.encode()
        assert record["article_sha256"] == sha(encoded)
        assert len({q["intent"] for q in record["queries"]}) == 9
        for query in record["queries"]:
            assert query["label_source"] == "synthetic_reference"
            assert query["forbidden"]
            supports = query["required_evidence"]
            if query["answerability"] == "UNANSWERABLE":
                assert not supports
            else:
                assert supports
            for source in supports:
                raw = encoded[source["byte_start"] : source["byte_end"]]
                assert (
                    raw.decode()
                    == source["quote"]
                    == article[source["start"] : source["end"]]
                )
                assert sha(raw) == source["quote_sha256"]
    assert Counter(
        q["answerability"] for record in records for q in record["queries"]
    ) == {"SOURCE": 942, "CONFLICT_REVIEW": 18, "UNANSWERABLE": 120}
