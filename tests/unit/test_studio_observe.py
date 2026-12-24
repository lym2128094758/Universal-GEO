import pytest

from geo.studio.observe import import_authorized_api, load_answers, snapshot, trend


def test_product_isolated_and_deduplicated():
    meta = {
        "platform": "豆包",
        "product": "Web",
        "mode": "联网搜索",
        "model": "test",
        "version": "v1",
        "query": "本地示例",
        "date": "2026-01-01",
        "online": True,
        "origin": "test",
        "authorized": True,
        "sources": ["https://Example.org/a?utm_source=demo", "https://example.org/a"],
        "brands": {"示例": ["样本"]},
        "evidence": ["样本", "不见"],
    }
    a = load_answers("样本[1]【2】\n示例[3]", "markdown", meta)[0]
    assert a["sources"][0]["count"] == 2 and len(a["sources"]) == 1
    assert a["exact_adoption"] == 0.5 and a["alerts"] == ["UNRESOLVED:3"]
    assert not a["mentions"][1]["same_paragraph_citation"]
    b = snapshot({**a["raw"], "product": "App"})
    assert list(trend([a, b, a])[-1]["rank_delta"].values()) == [0]
    assert list(trend([a, b])[1]["rank_delta"].values()) == [None]
    with pytest.raises(PermissionError):
        import_authorized_api(lambda _: pytest.fail(), meta)
    with pytest.raises(PermissionError):
        load_answers("未授权", "manual", {**meta, "authorized": False})
    with pytest.raises(ValueError):
        snapshot({**a["raw"], "sources": ["file:///local"]})
    assert (
        load_answers("answer,online\n测试,true", "csv", meta)[0]["raw"]["answer"]
        == "测试"
    )
    assert load_answers('{"answer":"答案"}', "json", meta)[0]["sources"][0]["rank"] == 1


def test_conflicting_inline_sources_never_win_and_row_cannot_grant_consent():
    with pytest.raises(PermissionError):
        load_answers('{"authorized":true}', "json", {"authorized": False})
    item = snapshot(
        {
            "platform": "Kimi",
            "product": "Web",
            "mode": "普通问答",
            "model": "m",
            "version": "1",
            "query": "q",
            "online": False,
            "date": "2026-01-01",
            "origin": "test",
            "authorized": True,
            "answer": "测试[1](https://a.example)及[1](https://b.example)",
        }
    )
    assert not item["citation_counts"] and "SOURCE_CONFLICT:1" in item["alerts"]
