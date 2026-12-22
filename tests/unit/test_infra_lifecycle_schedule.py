from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import OperationalError

from geo.application.lifecycle_scheduler import run_scheduler


def test_scheduler_retries_pauses_and_recovers_without_real_clock():
    base = datetime(2026, 12, 23, tzinfo=UTC)
    days = iter((0, 30, 90, 180))
    observations, delays, statuses = [], [], []
    quiet = iter((False, True, False, False, False))

    def tick(now):
        observations.append((now - base).days)
        if len(observations) == 1:
            raise OperationalError("simulated", {}, Exception("offline"))
        return 2 if len(observations) == 2 else 0

    def wait(delay):
        delays.append(delay)
        return len(delays) == 5

    run_scheduler(
        tick,
        lambda: base + timedelta(days=next(days)),
        lambda: next(quiet),
        wait,
        statuses.append,
        interval=20,
    )
    assert observations == [0, 30, 90, 180]
    assert delays == [40, 40, 20, 20, 20]
    assert [sample["state"] for sample in statuses] == [
        "DATABASE_UNAVAILABLE",
        "PAUSED",
        "SCANNED",
        "SCANNED",
        "SCANNED",
    ]
