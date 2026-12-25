import logging
import threading

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout

from geo.studio import api
from geo.studio.store import Store


class Stop:
    def __init__(self):
        self.delays = []
        self.stopped = False

    def is_set(self):
        return self.stopped

    def wait(self, delay):
        self.delays.append(delay)
        if len(self.delays) > 12:
            raise AssertionError("no recovery")
        return self.stopped


def disconnect():
    return OperationalError(
        "PRIVATE SQL",
        {"query": "PRIVATE DATA"},
        OSError("PRIVATE ADDRESS"),
        connection_invalidated=True,
    )


@pytest.mark.parametrize("phase", ["schedule", "claim", "pool"])
def test_recovers_without_leaking_sql_or_parameters(phase, caplog):
    stop = Stop()
    attempts = []

    class Queue:
        def read(self, *args):
            if phase == "schedule":
                self.flaky()
            return []

        def flaky(self):
            attempts.append(1)
            if len(attempts) < 8:
                raise (
                    PoolTimeout("PRIVATE TIMEOUT") if phase == "pool" else disconnect()
                )

        def run_one(self, _):
            if phase != "schedule":
                self.flaky()
            stop.stopped = True
            return True

    with caplog.at_level(logging.WARNING):
        api.run_loop(Queue(), stop, True)
    assert len(attempts) == 8
    assert stop.delays == [1, 2, 4, 8, 16, 30, 30]
    assert "PRIVATE" not in caplog.text and "retry" in caplog.text


def test_interruptible_retry():
    done = threading.Event()

    class Queue:
        def run_one(self, _):
            done.set()
            raise disconnect()

    api.run_loop(Queue(), done)


@pytest.mark.parametrize(
    "error",
    [
        TypeError("unexpected"),
        OperationalError(None, None, type("Bad", (OSError,), {"sqlstate": "42601"})()),
    ],
)
def test_programming_fault_is_not_a_transient_disconnect(error):
    class Queue:
        def run_one(self, _):
            raise error

    with pytest.raises(type(error)):
        api.run_loop(Queue(), Stop())


def test_retry_cooldown_resets_on_success():
    stop = Stop()
    stream = iter([False, False, True, False, None])

    class Queue:
        def run_one(self, _):
            item = next(stream)
            if item is None:
                stop.stopped = True
            if item is False:
                raise disconnect()
            return True

    api.run_loop(Queue(), stop)
    assert stop.delays == [1, 2, 1]


def test_heartbeat_survives_transient_disconnect(monkeypatch):
    store = Store(None)
    hits = []
    finished = threading.Event()
    real_wait = threading.Event.wait

    def short_wait(self, timeout=None):
        return real_wait(self, 0.001 if timeout == 8 else timeout)

    def pulse(job, checkpoint=None, status="running", **kwargs):
        hits.append(status)
        if len(hits) == 1:
            raise disconnect()
        if status == "running":
            finished.set()

    def handle(*_):
        if not finished.wait(1):
            raise AssertionError("no heartbeat")
        return True

    monkeypatch.setattr(threading.Event, "wait", short_wait)
    monkeypatch.setattr(store, "claim", lambda: {"id": 1})
    monkeypatch.setattr(store, "pulse", pulse)
    assert store.run_one(handle)
    assert hits[-1] == "done" and hits.count("running") >= 2
