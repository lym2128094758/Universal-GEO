"""Append-only project snapshots. PostgreSQL row locks fence expired workers."""

import json
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout

logger = logging.getLogger(__name__)


def transient(error):
    """Connection loss, temporary unavailability or pool starvation only."""
    if isinstance(error, PoolTimeout):
        return True
    state = getattr(error.orig, "sqlstate", None)
    return (
        error.connection_invalidated
        or (isinstance(error, OperationalError) and not state)
        or bool(
            state
            and (
                state.startswith("08") or state in {"53300", "57P01", "57P02", "57P03"}
            )
        )
    )


class Conflict(ValueError):
    pass


def encoded(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)


@dataclass(frozen=True)
class PendingWrite:
    """Short database-only work committed together with the final lease check."""

    apply: Callable[["Store"], object]


class Store:
    def __init__(self, engine, *, connection=None):
        self.engine = engine
        self._connection = connection

    def bind(self, connection):
        """Use an existing transaction for reads protected by its locks."""
        if connection.engine is not self.engine or not connection.in_transaction():
            raise ValueError("requires active transaction on same engine")
        return Store(self.engine, connection=connection)

    def rows(self, sql, **args):
        if self._connection is not None:
            if not self._connection.in_transaction():
                raise RuntimeError("transaction ended")
            return [
                dict(row)
                for row in self._connection.execute(text(sql), args).mappings()
            ]
        with self.engine.begin() as db:
            return [dict(row) for row in db.execute(text(sql), args).mappings()]

    def save(self, space, kind, name, body, base=0):
        if not all((space, kind, name)) or base < 0:
            raise ValueError("missing identity")
        try:
            result = self.rows(
                """INSERT INTO geo_studio.records(space,kind,name,revision,body)
                SELECT :s,:k,:n,:r,CAST(:b AS jsonb)
                WHERE :r=1 OR EXISTS (SELECT FROM geo_studio.records
                WHERE space=:s AND kind=:k AND name=:n AND revision=:r-1)
                RETURNING revision""",
                s=space,
                k=kind,
                n=name,
                b=encoded(body),
                r=base + 1,
            )
        except IntegrityError as exc:
            raise Conflict("stale revision") from exc
        if not result:
            raise Conflict("missing revision")
        return result[0]["revision"]

    def read(self, space, kind, name=None, history=False):
        return self.rows(
            "SELECT "
            + ("" if history else "DISTINCT ON (name) ")
            + """name,revision,body,created FROM geo_studio.records
            WHERE space=:s AND kind=:k AND (CAST(:n AS text) IS NULL OR name=:n)
            ORDER BY name,revision DESC""",
            s=space,
            k=kind,
            n=name,
        )

    def enqueue(self, space, kind, payload, key, priority=0):
        row = self.rows(
            """INSERT INTO geo_studio.jobs(id,space,kind,payload,dedup,priority)
          VALUES(:id,:s,:k,CAST(:p AS jsonb),:d,:pri)
          ON CONFLICT(space,dedup) DO UPDATE SET dedup=excluded.dedup
          WHERE jobs.payload=excluded.payload AND jobs.kind=excluded.kind RETURNING id""",
            id=uuid4(),
            s=space,
            k=kind,
            p=encoded(payload),
            d=key,
            pri=priority,
        )
        if not row:
            raise Conflict("idempotency key already used")
        return row[0]["id"]

    def claim(self, ttl=30):
        rows = self.rows(
            """WITH next AS (SELECT id FROM geo_studio.jobs
          WHERE status='queued' OR (status='running' AND lease<=clock_timestamp())
          ORDER BY priority DESC,created LIMIT 1 FOR UPDATE SKIP LOCKED)
          UPDATE geo_studio.jobs j SET owner=:o,attempt=attempt+1,status='running',
          lease=clock_timestamp()+make_interval(secs=>:ttl),updated=clock_timestamp(),error=NULL
          FROM next WHERE j.id=next.id RETURNING j.*""",
            o=uuid4(),
            ttl=ttl,
        )
        return rows[0] if rows else None

    def pulse(self, job, checkpoint=None, status="running", result=None, error=None):
        if status not in ("running", "done", "failed"):
            raise ValueError(status)
        ok = self.rows(
            """UPDATE geo_studio.jobs SET checkpoint=COALESCE(CAST(:c AS jsonb),checkpoint),
          status=:st,lease=clock_timestamp()+interval '30 seconds',updated=clock_timestamp(),
          result=CAST(:r AS jsonb),error=:e WHERE id=:id AND owner=:o AND status='running'
          AND lease>clock_timestamp() RETURNING id""",
            id=job["id"],
            o=job["owner"],
            st=status,
            c=encoded(checkpoint) if checkpoint is not None else None,
            r=encoded(result),
            e=error,
        )
        if not ok:
            raise Conflict("lost lease")

    def control(self, space, job, action):
        state, allowed = {
            "pause": ("paused", ["queued", "running"]),
            "cancel": ("cancelled", ["queued", "running", "paused", "failed"]),
            "resume": ("queued", ["paused"]),
            "retry": ("queued", ["failed"]),
        }[action]
        if not self.rows(
            """UPDATE geo_studio.jobs SET status=:st,owner=NULL,lease=NULL,updated=clock_timestamp()
            WHERE id=:i AND space=:s AND status=ANY(:a) RETURNING id""",
            i=job,
            s=space,
            a=allowed,
            st=state,
        ):
            raise Conflict("transition denied")

    def run_one(self, dispatch):
        job = self.claim()
        if not job:
            return False
        stop = threading.Event()

        def beat():
            while not stop.wait(8):
                try:
                    self.pulse(job)
                except Conflict:
                    break
                except (DBAPIError, PoolTimeout) as error:
                    if not transient(error):
                        raise
                    logger.warning("Studio heartbeat interrupted, retry on next beat")

        worker = threading.Thread(target=beat, daemon=True)
        worker.start()
        try:
            try:
                value = dispatch(job, lambda point: self.pulse(job, point))
                if isinstance(value, PendingWrite):
                    with self.engine.begin() as db:
                        writer = self.bind(db)
                        result = value.apply(writer)
                        writer.pulse(job, status="done", result=result)
                else:
                    self.pulse(job, status="done", result=value)
            except Exception as exc:  # noqa: BLE001 - isolate task errors at the worker boundary
                self.pulse(job, status="failed", error=type(exc).__name__)
        except Conflict:
            pass
        finally:
            stop.set()
            worker.join()
        return True
