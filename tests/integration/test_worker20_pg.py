"""Cancelled, retried and interrupted lifecycle checks on a disposable PostgreSQL database."""

import threading
from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config

from geo.build_lifecycle import schedule
from geo.studio import api
from geo.studio.monitor7 import create_monitor
from geo.studio.research2 import construct
from geo.studio.store import Store


@pytest.mark.parametrize("action", ["cancel", "pause", "crash", "expired"])
def test_lifecycle_writes_and_completion_cannot_diverge(db, monkeypatch, action):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    space = "isolated-worker"
    fields = dict.fromkeys(
        ("platform", "product", "industry", "article_type", "intent", "model"), "demo"
    )
    scope, body = construct(
        space, "STR_CORE_0001", fields | {"start": "2020-01-01", "end": "2099-01-01"}
    )
    store.save(space, "scope2", scope, body)
    store.save(space, "monitor7", scope, create_monitor(space, scope, body))
    key = schedule(store, space, datetime.now(UTC))
    real = api.scan_space
    stop = threading.Event()

    original = store.run_one

    def once(handler):
        try:
            return original(handler)
        finally:
            stop.set()

    monkeypatch.setattr(store, "run_one", once)

    def interrupt(writer, project, *args, **kwargs):
        stop.set()
        result = real(writer, project, *args, **kwargs)
        assert len(result) == 18
        if action == "crash":
            raise RuntimeError("injected after writes")
        if action == "expired":
            store.rows(
                "UPDATE geo_studio.jobs SET lease=clock_timestamp()-interval '1 second' WHERE id=:i RETURNING id",
                i=key,
            )
        else:
            store.control(space, key, action)
        return result

    monkeypatch.setattr(api, "scan_space", interrupt)
    api.run_loop(store, stop)

    def job():
        return store.rows(
            "SELECT status,attempt,result,error FROM geo_studio.jobs WHERE id=:i", i=key
        )[0]

    expected = {
        "cancel": "cancelled",
        "pause": "paused",
        "crash": "failed",
        "expired": "running",
    }
    assert job()["status"] == expected[action]
    assert not store.read(space, "profile", history=True), (
        "uncommitted scan became visible"
    )
    for kind in ("scope2", "monitor7"):
        assert len(store.read(space, kind, history=True)) == 1
    if action == "cancel":
        assert store.claim() is None
        return
    if action != "expired":
        store.control(space, key, "retry" if action == "crash" else "resume")

    def complete(*args, **kwargs):
        stop.set()
        return real(*args, **kwargs)

    monkeypatch.setattr(api, "scan_space", complete)
    stop.clear()
    api.run_loop(store, stop)
    final = job()
    assert final["status"] == "done" and final["attempt"] == 2 and not final["error"]
    assert len(store.read(space, "profile", history=True)) == len(final["result"]) == 18
    for kind in ("scope2", "monitor7"):
        assert len(store.read(space, kind, history=True)) == 2
