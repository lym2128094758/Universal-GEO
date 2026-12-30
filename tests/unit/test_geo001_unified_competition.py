import json
from dataclasses import replace

import pytest

from geo.application import unified_competition as engine
from scripts.geo001_recount import OUT, read, rows
from scripts.geo001_shadow import coverage, fixture
from scripts.review001_desk import DEMO, shadow_report
from scripts.run_geo001_round1 import analyze, validate_pool


@pytest.mark.parametrize("i", range(10))
def test_real_competition(i):
    c = fixture(i)
    r = engine.explain_decision(c)
    assert r == engine.explain_decision(c)
    items = r["candidates"]
    assert all(sum(x.method == m for x in items) == 1 for m in engine.CONTROLS)
    assert (
        len(
            {
                x.strategy_id
                for x in items
                if x.verification_status == "PENDING_REVIEW"
                and x.score is not None
                and x.method not in engine.CONTROLS
            }
        )
        >= 3
    )
    assert len({x.candidate_id for x in items}) == len(items)
    (winner,) = [x for x in items if x.selection_status == "SELECTED"]
    assert winner.method not in (*engine.CONTROLS, "FOCUS") and winner.score > 0
    assert winner.score == max(
        x.score
        for x in items
        if x.method not in engine.CONTROLS and x.score is not None
    )
    assert not any(
        r[k] for k in ("approved", "authorized_for_save", "publish", "training")
    )
    for x in items:
        assert engine.Candidate.model_validate_json(x.model_dump_json()) == x
        t = engine.replay(c.source, x)
        assert engine.replay(t, x, True) == c.source
        assert x.selection_status == "SELECTED" or x.fallback_reason
        if x.method == "FOCUS":
            assert "MISSING_PREREQUISITE" in x.fallback_reason and x.score is None
        for span in x.target_blocks:
            assert (
                c.source.encode()[span.byte_start : span.byte_end].decode()
                == span.before
            )
        if x is winner:
            assert r["preview"] == t != c.source


@pytest.mark.parametrize(
    "change",
    [
        {"permitted": False},
        {"frozen": ((0, 1),)},
        {"expected_version": "old"},
        {"strategy_version": "old"},
        {"facts": ("external",)},
        {"questions": ("Q", "Q")},
    ],
)
def test_stop_before_recall(change, monkeypatch):
    monkeypatch.setattr(engine, "recall_candidates", lambda *a: pytest.fail("recalled"))
    c = replace(fixture(0), **change)
    r = engine.explain_decision(c)
    assert r["method"] == "NO_OP" and r["preview"] == c.source


@pytest.mark.parametrize(
    "change",
    [
        {"tier": "C"},
        {"active": False},
        {"sentence": "伪造事实。"},
        {"article_version_id": "stale"},
    ],
)
def test_definition_scope(change):
    c = fixture(0)
    r = engine.explain_decision(replace(c, definition=replace(c.definition, **change)))
    assert r["reason"] == "FACT_CONFLICT" and r["preview"] == c.source


def test_timeout_empty_and_budget(monkeypatch):
    c = fixture(0)
    assert engine.explain_decision(c, timeout=0)["reason"] == "TIMEOUT"
    assert engine.explain_decision(replace(c, chars=0))["preview"] == c.source
    monkeypatch.setattr(engine, "recall_candidates", lambda *_: iter(()))
    assert engine.explain_decision(c)["method"] == "NO_OP"


def test_no_quota_and_no_hidden_features(monkeypatch):
    c = fixture(0)
    with pytest.raises(TypeError):
        replace(c, hidden="held", reference="text", post_score=1)
    monkeypatch.setattr(engine, "score_candidates", lambda *_: 0)
    assert engine.explain_decision(c)["method"] == "NO_OP"


def test_version_order_duplicate_and_incomplete():
    c = fixture(0)
    base = [engine.compile_candidate(c, m, c.source) for m in engine.CONTROLS[:2]]
    pool = [
        *base,
        *(engine.compile_candidate(c, *x) for x in engine.recall_candidates(c)),
    ]
    rank, pick = engine.select_candidate_set(pool, c)
    assert engine.select_candidate_set(list(reversed(pool)), c) == (rank, pick)
    for invalid in (
        [],
        [None],
        pool + [pick],
        base + [pick.model_copy(update={"score": 99999})],
        base + [pick.model_copy(update={"operation_ids": ("unregistered",)})],
    ):
        with pytest.raises(ValueError):
            engine.select_candidate_set(invalid, c)
    data = pick.model_dump()
    del data["trace"]
    with pytest.raises(ValueError):
        engine.Candidate.model_validate(data)
    with pytest.raises(ValueError):
        engine.replay(c.source + "!", pick)
    with pytest.raises(ValueError):
        engine.replay(c.source, pick.model_copy(update={"output_digest": "stale"}))


def test_desk_is_readonly():
    report = shadow_report(*DEMO)
    assert DEMO[0] in report and all(m in report for m in engine.CONTROLS)
    assert "待核声明" in report and "UNKNOWN" in report


def test_coverage_and_public_rerun():
    pool = rows(OUT / "pool.csv")
    parents, ops = coverage(pool)
    assert (len(parents), len(ops), sum(int(x["changed"]) for x in ops)) == (18, 62, 42)
    assert sum(x["selected"] for x in parents) == 1
    for name, data in analyze().items():
        if name.endswith(".json"):
            assert read(OUT / name) == json.loads(json.dumps(data))
        else:
            assert rows(OUT / name) == [
                {k: str(v) for k, v in row.items()} for row in data
            ]
    pool[0]["choice"] = "REJECTED"
    with pytest.raises(ValueError):
        validate_pool(pool, rows(OUT / "families.csv"))
