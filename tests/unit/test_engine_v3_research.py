import pytest

from scripts import engine_v3_panel as mod
from scripts.engine_v3_blind import PAGE
from scripts.engine_v3_evidence import observation
from scripts.engine_v3_panel import simulate
from scripts.engine_v3_stats import holm, paired


def test_no_power_for_zero_discordance():
    a = paired([0] * 180)
    assert a["p"] == 1 and a["mde80"] is None and a["tie"] == 180
    b = paired([1] * 5)
    assert b["p"] == 0.0625
    holm([b, a])
    assert b["holm"] == 0.125 and a["holm"] == 1
    with pytest.raises(ValueError):
        paired([])


def report():
    return {
        "platform": "local",
        "entry": "offline",
        "model": "fixture",
        "time": "2026-01-02T02:00:00+00:00",
        "mode": "simulation",
        "intent": "case",
        "sources": ["A", "B"],
        "order": ["B", "A"],
        "citation_position": 2,
        "adopted": None,
        "evidence": "原文片段",
        "change": None,
        "confidence": 0.4,
        "environment": "SIMULATED",
    }


@pytest.mark.parametrize(
    "overrides",
    [
        {"time": "2026-01-01"},
        {"environment": "PRODUCTION"},
        {"confidence": float("nan")},
        {"confidence": True},
        {"order": ["A", "A"]},
        {"citation_position": 0},
        {"business": True},
        {"evidence": ""},
    ],
)
def test_invalid_observation(overrides):
    with pytest.raises(ValueError):
        observation(report() | overrides)


def test_no_production():
    x = observation(report())
    assert x["business"] is None and not x["training"] and not x["production_update"]


def test_sparse_ranking(monkeypatch):
    monkeypatch.setattr(
        mod,
        "rank",
        lambda q, d, i: {"bm25": [], "bge_m3_pgvector": [{"key": k} for k in d]},
    )
    monkeypatch.setattr(
        mod, "grade", lambda s, r: {"hit": 1, "answer": 1, "context": True}
    )
    records = simulate(
        {"T0001": "不匹配。", "C0": "其他来源。"}, "什么？", None, {}, "A0", "F"
    )
    assert len(records) == 9 and all(r["business"] is None for r in records)


def test_review_no_network_or_votes():
    assert (
        "connect-src 'none'" in PAGE and "ratings:{}" in PAGE and "fetch(" not in PAGE
    )
    assert "crypto.getRandomValues" in PAGE and "localStorage" in PAGE
