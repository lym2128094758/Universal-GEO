"""Independent failure injection; use only disposable geo_test_* databases."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event

from geo.studio.api import studio
from geo.studio.flow import feedback, run_article
from geo.studio.obs2 import fixtures, import_demo, persist
from geo.studio.store import Conflict, Store


@pytest.fixture
def isolated(db):
    assert db.url.database.startswith("geo_test_")
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    for space in ("one", "two"):
        store.save("_", "project", space, {"description": "independent"})
    return store


def _article(store):
    doc = {
        "name": "doc",
        "text": Path("configs/studio_flow_sample.md").read_text(encoding="utf8"),
        "format": "markdown",
        "frozen": [],
        "query": "自习室预约",
    }
    store.save("one", "article", "doc", doc)
    run = run_article(store, "one", "doc", 1, ["自习室预约"], [], "AUTO", 2)
    assert run["rounds"]
    return {
        "space": "one",
        "execution_id": run["execution_id"],
        "round": 1,
        "action": "accept",
    }


def test_feedback_uses_one_transaction_connection(isolated):
    payload = _article(isolated)
    engine = create_engine(
        isolated.engine.url,
        pool_size=1,
        max_overflow=0,
        pool_timeout=0.3,
        hide_parameters=True,
    )
    try:
        result = feedback(Store(engine), payload)
        assert result["result_revision"] == 2 and result["actual"] is None
        assert engine.pool.checkedout() == 0
    finally:
        engine.dispose()


def test_feedback_transaction_rolls_back_and_two_racing_accepts_commit_once(isolated):
    store = isolated
    payload = _article(store)
    with pytest.raises(PermissionError):
        feedback(store, {**payload, "space": "two"})
    inserted = []

    def inject(conn, cursor, statement, parameters, context, executemany):
        if "INSERT INTO geo_studio.records" in statement:
            inserted.append(1)
            if len(inserted) == 2:
                raise RuntimeError("simulated interruption")

    event.listen(store.engine, "before_cursor_execute", inject)
    try:
        with pytest.raises(RuntimeError, match="simulated interruption"):
            feedback(store, payload)
    finally:
        event.remove(store.engine, "before_cursor_execute", inject)
    assert not store.read("one", "flow_feedback")
    assert len(store.read("one", "article", "doc", True)) == 1
    gate = Barrier(2)

    def accept(_):
        gate.wait(timeout=8)
        try:
            result = feedback(store, payload)
            assert not result["authorized"] and result["actual"] is None
            return 1
        except Conflict:
            return 0

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(accept, range(2))) == 1
    assert len(store.read("one", "flow_feedback")) == 1
    assert len(store.read("one", "article", "doc", True)) == 2
    assert not store.read("two", "article")
    assert store.engine.pool.checkedout() == 0


def test_atomic_duplicate_import_and_mismatch_rollback(isolated):
    store = isolated
    data = import_demo(fixtures(), True)
    barrier = Barrier(4)

    def submit(_):
        barrier.wait(timeout=8)
        return persist(store, "one", data)

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(submit, range(4)))
    assert sum(r["added"] for r in results) == 16
    assert sum(r["duplicates"] for r in results) == 48
    with pytest.raises(ValueError, match="撤销"):
        persist(
            store, "one", [{**data[0], "id": "other"}, {**data[1], "answer": "changed"}]
        )
    assert len(store.read("one", "obs2")) == 16
    assert not store.read("two", "obs2")
    assert store.engine.pool.checkedout() == 0


def test_queue_owner_fence_checkpoint_recovery_and_read_scope(isolated):
    store = isolated
    with TestClient(
        studio(store.engine, workers=0), base_url="http://127.0.0.1"
    ) as client:
        job = store.enqueue("one", "diagnosis", {"text": "合成材料"}, "key")
        assert (
            client.get(f"/api/jobs/{job}", params={"space": "two"}).status_code == 404
        )
        assert (
            client.post(
                "/api/dr2", json={"action": "backup", "confirm": True}
            ).status_code
            == 403
        )
        barrier = Barrier(5)

        def claim(_):
            barrier.wait(timeout=8)
            return store.claim()

        with ThreadPoolExecutor(5) as pool:
            winners = [v for v in pool.map(claim, range(5)) if v]
        assert len(winners) == 1 and winners[0]["id"] == job
        old = winners[0]
        store.pulse(old, {"completed": [1]})
        store.control("one", job, "pause")
        store.control("one", job, "resume")
        current = store.claim()
        assert current["checkpoint"] == {"completed": [1]}
        with pytest.raises(Conflict):
            store.pulse(old, status="done", result={"discard": True})
        store.pulse(current, status="done", result={"valid": True})
        row = client.get(f"/api/jobs/{job}", params={"space": "one"}).json()
        assert row["result"] == {"valid": True} and row["attempt"] == 2
        assert not store.claim()
        # Count actual database round trips instead of inferring query complexity
        # from an in-memory path that never contacts a database.
        calls = []

        def count(*_):
            calls.append(1)

        def get_project():
            calls.clear()
            event.listen(store.engine, "before_cursor_execute", count)
            try:
                result = client.get("/api/project", params={"space": "one"})
                assert result.status_code == 200
                return len(calls), len(result.json()["articles"])
            finally:
                event.remove(store.engine, "before_cursor_execute", count)

        baseline, n = get_project()
        assert n == 0 and baseline > 0
        for i in range(25):
            store.save("one", "article", str(i), {"text": f"合成文章{i}"})
        larger, n = get_project()
        assert n == 25 and larger == baseline
        print(f"project SQL count for 0 / 25 articles = {baseline} / {larger}")
    assert store.engine.pool.checkedout() == 0
