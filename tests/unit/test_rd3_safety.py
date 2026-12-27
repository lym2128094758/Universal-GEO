from scripts.rd3_safety351 import pairs, risk


def test_pairs_have_distinct_labels_and_topics():
    data = list(pairs())
    assert len(data) == len({(x["topic"], x["error"]) for x in data}) == 520
    assert all(len({x[k] for k in ("source", "safe", "danger")}) == 3 for x in data)
    assert not {x["topic"] for x in data if x["split"] == "development"} & {
        x["topic"] for x in data if x["split"] == "topic_transfer"
    }
    assert risk("建议采用", "保证采用")
    assert not risk("测试。", "测试。")
