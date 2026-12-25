"""Observe Studio workers in a disposable PostgreSQL database during bursts and idle periods."""

import json
import threading
from time import monotonic, sleep

from sqlalchemy import event
from sqlalchemy.exc import OperationalError

from geo.studio.api import run_loop
from geo.studio.service import DEMO, seed
from geo.studio.store import Store


def exercise(engine, duration, output=None):
    name = engine.url.database
    if not name.startswith("geo_test_") or len(name) != 41 or not 0 < duration <= 86400:
        raise ValueError("requires a scoped pytest database and bounded duration")
    store = Store(engine)
    seed(store)
    stop = threading.Event()
    inject = threading.Event()
    lock = threading.Lock()
    faults = []
    samples = []
    started = monotonic()

    @event.listens_for(engine, "before_cursor_execute")
    def outage(conn, cursor, statement, params, ctx, many):
        if "WITH next AS" in statement and inject.is_set():
            with lock:
                if inject.is_set():
                    inject.clear()
                    faults.append(round(monotonic() - started, 3))
                    raise OperationalError(
                        None,
                        None,
                        ConnectionError("synthetic outage"),
                        connection_invalidated=True,
                    )

    workers = [
        threading.Thread(target=run_loop, args=(store, stop, i == 0), daemon=True)
        for i in range(3)
    ]
    sent = 0
    peak = 0
    for w in workers:
        w.start()
    try:
        burst = 0
        due = 0
        thresholds = [duration / 3, duration * 2 / 3] if duration >= 30 else [0]
        while True:
            t = monotonic() - started
            if thresholds and t >= thresholds[0]:
                thresholds.pop(0)
                inject.set()
            if t >= due and t < duration:
                count = (1, 5, 18, 3)[burst % 4]
                for i in range(count):
                    key = f"soak/{sent}"
                    payload = {**DEMO, "text": DEMO["text"] + f"\n\n第{sent}组对照。"}
                    job = store.enqueue("离线示例", "diagnosis", payload, key)
                    if i == 0 and job != store.enqueue(
                        "离线示例", "diagnosis", payload, key
                    ):
                        raise ValueError("duplicate enqueue")
                    sent += 1
                burst += 1
                due = t + min(12, duration / 2)
            row = store.rows("""SELECT count(*) FILTER (WHERE status='done' AND kind='diagnosis') AS completed,
                count(*) FILTER (WHERE status='failed') AS failed,
                count(*) FILTER (WHERE status IN ('queued','running')) AS pending,
                count(*) FILTER (WHERE attempt>1) AS retried,
                count(*) FILTER (WHERE kind='lifecycle' AND status='done') AS scans
                FROM geo_studio.jobs""")[0]
            peak = max(peak, engine.pool.checkedout())
            if not all(w.is_alive() for w in workers) or row["failed"]:
                raise RuntimeError("unexpected worker exit or failed job")
            elapsed = round(monotonic() - started, 3)
            if not samples or elapsed >= samples[-1]["seconds"] + 5:
                samples.append(
                    {
                        "seconds": elapsed,
                        "sent": sent,
                        "checked_out": engine.pool.checkedout(),
                        **row,
                    }
                )
            if (
                t >= duration
                and not row["pending"]
                and row["scans"] >= 2
                and not inject.is_set()
            ):
                break
            if t > duration + 25:
                raise RuntimeError("queue did not drain")
            sleep(0.25)
    finally:
        stop.set()
        for w in workers:
            w.join(5)
        event.remove(engine, "before_cursor_execute", outage)
    report = {
        "fixture": "SYNTHETIC_LOCAL",
        "seconds": elapsed,
        "workers": len(workers),
        "sent": sent,
        "disconnect_injection_s": faults,
        "stopped": all(not w.is_alive() for w in workers),
        "pool_remaining": engine.pool.checkedout(),
        "peak_sampled_checked_out": peak,
        "samples": samples,
        **row,
    }
    if output:
        with output.open("x", encoding="utf8") as stream:
            json.dump(report, stream, indent=2)
    return report
