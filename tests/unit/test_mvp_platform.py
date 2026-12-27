import json
from datetime import UTC, datetime, timedelta

import pytest

from geo.studio.mvp_platform import SCOPE, calibration, ingest, recommend, tasks


def example():
    return {
        "platform": "豆包",
        "product": "Web",
        "model": "test",
        "version": "1",
        "mode": "联网搜索",
        "online": True,
        "observed_at": "2025-01-01T00:00:00+00:00",
        "session": "sample",
        "settings": "普通",
        "industry": "教育",
        "intent": "比较",
        "article_type": "说明",
        "strategy": "A",
        "operation": "O",
        "query": "说明？",
        "answer": "资料[1]",
        "sources": ["https://example.org"],
        "origin": "演练",
        "authorized": True,
        "reviewed": True,
        "gain": 0.2,
        "non_target": 0,
    }


def test_import_and_fences():
    now = datetime(2025, 1, 2, tzinfo=UTC)
    rows = ingest(
        json.dumps([example() | {"query": str(i)} for i in range(6)]).encode(),
        "json",
        now,
    )
    assert len(rows[0]["citations"]) == 1
    s = {k: rows[0][k] for k in SCOPE}
    assert recommend(rows, [s], [1], now)["mode"] == "单平台"
    for delta in (-1, 32):
        assert recommend(rows, [s], [1], now + timedelta(days=delta))["mode"] == "通用"
    assert recommend(rows[:1] * 9, [s], [1], now)["mode"] == "通用"
    b = s | {"product": "API"}
    assert recommend(rows, [s, b | {"platform": "Kimi"}], [1, 2], now)["mode"] == "通用"
    assert recommend(rows, [b], [1], now)["mode"] == "通用"
    with pytest.raises(PermissionError):
        ingest(json.dumps(example() | {"authorized": False}).encode(), "manual", now)
    with pytest.raises(ValueError):
        ingest(json.dumps(example()).encode(), "manual", now - timedelta(days=3))
    assert len(tasks(now.date(), "monthly", "豆包")) == 18


def test_reversed_rank_and_empty():
    x = {"sources": ["a", "b", "c"], "answer": "甲", "gain": 1}
    y = {"sources": ["c", "b", "a"], "answer": "乙", "gain": -1}
    r = calibration(x, y)
    assert (
        r["kendall"] == r["spearman"] == -1 and r["jaccard"] == 1 and not r["direction"]
    )
    assert calibration(x, y | {"sources": []})["spearman"] is None
