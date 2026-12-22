"""Bounded, resumable lifecycle scan. The caller supplies trusted scope and time."""

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from geo.infrastructure.db.repos.strategy_review import scan
from geo.infrastructure.llm.budget import tenant_connection


def tick(engine: Engine, tenant: UUID, platform: str, model: str, now: datetime) -> int:
    if not platform or not model or now.utcoffset() is None:
        raise ValueError("Lifecycle scans require a platform, model and aware clock.")
    with tenant_connection(engine, tenant) as db:
        return scan(db, tenant, platform, model, now)


def run_scheduler(
    run_tick: Callable[[datetime], int],
    clock: Callable[[], datetime],
    paused: Callable[[], bool],
    wait: Callable[[float], bool],
    report: Callable[[dict], None],
    *,
    interval: float,
) -> None:
    """One transaction per tick. Failed ticks have no success marker."""
    if not 0 < interval <= 3600:
        raise ValueError("Scan interval is outside the supported range.")
    failures = 0
    while True:
        status = {"state": "PAUSED", "enqueued": None}
        if not paused():
            try:
                status = {
                    "state": "SCANNED",
                    "enqueued": run_tick(clock().astimezone(UTC)),
                }
                failures = 0
            except SQLAlchemyError:
                failures += 1
                status = {"state": "DATABASE_UNAVAILABLE", "enqueued": None}
        report(status)
        if wait(min(3600.0, interval * 2 ** min(failures, 6))):
            break
