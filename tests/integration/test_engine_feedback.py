from datetime import UTC, datetime, timedelta

import pytest

from geo.studio.engine_feedback import feedback, reduce_ledger
from geo.studio.engine_v1 import transact
from geo.studio.review2 import ARCHIVE
from scripts.engine_learning import flags
from scripts.engine_review import import_cards
from tests.integration.test_engine_v1 import unit  # noqa: F401


def test_versioned_feedback_and_revoke(unit):  # noqa: F811
    st, p, _t = unit
    transact(st, p | {"action": "deterministic"})
    row = {k: p[k] for k in ("space", "task", "name", "revision")} | {
        "step": 1,
        "index": 1,
        "kind": "人工重写",
        "note": "隔离演练",
    }
    assert not feedback(st, row)["duplicate"]
    assert feedback(st, row)["duplicate"]
    item = st.read(p["space"], "engine_feedback")[0]["body"]
    assert (
        not item["training"] and item["actual"] is None and item["propensity"] is None
    )
    with pytest.raises(PermissionError):
        feedback(st, row | {"kind": "采纳排版"})
    from geo.studio.store import Conflict

    with pytest.raises(Conflict):
        feedback(st, row | {"index": 999})
    with pytest.raises(ValueError):
        feedback(st, row | {"actual": 1})
    transact(st, p | {"action": "revoke"})
    with pytest.raises(PermissionError):
        feedback(st, row)


def test_blind_cards_grant_nothing(unit):  # noqa: F811
    st, _, _ = unit
    row = {
        "id": "demo",
        "source": "第一句。",
        "A": "第一句。",
        "B": "新句。",
        "questions": ["什么？", "还有呢？"],
        "evidence": ["第一句。"],
    }
    assert import_cards(st, [row]) == 1
    assert import_cards(st, [row]) == 0
    with pytest.raises(ValueError):
        import_cards(st, [row | {"B": "别句。"}])
    assert st.read(ARCHIVE, "rv_index", "demo")[0]["body"]["prediction"] is None
    assert not st.read(ARCHIVE, "rv_甲")


def test_feedback_time_and_alert_deduplication():
    now = datetime.now(UTC)
    event = {"id": "a", "version": "1", "kind": "负漂移", "at": now.isoformat()}
    data = [
        event,
        event,
        event | {"id": "b"},
        event
        | {
            "id": "c",
            "kind": "平台版本变化",
            "at": (now + timedelta(days=1)).isoformat(),
        },
    ]
    assert len(reduce_ledger(data, now)) == 2
    assert len(flags(data, now)) == 1
    assert len(flags(data, now + timedelta(days=2))) == 2
