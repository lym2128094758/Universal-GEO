"""Transaction-bound, process-local source authorization for the internal workflow."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.engine import Connection, Transaction

from geo.application.content_models import VersionView
from geo.infrastructure.db.repos.article_repo import get_version


@dataclass(frozen=True)
class _Scope:
    db: Connection
    transaction: Transaction
    root: UUID
    versions: dict[UUID, VersionView]


_ACTIVE: ContextVar[_Scope | None] = ContextVar(
    "geo_workflow_internal_scope", default=None
)


@contextmanager
def _activate(
    db: Connection, root: UUID, checked: dict[UUID, VersionView]
) -> Iterator[None]:
    transaction = db.get_transaction()
    if transaction is None:
        raise RuntimeError("Continuation requires a database transaction.")
    token = _ACTIVE.set(_Scope(db, transaction, root, checked))
    try:
        yield
    finally:
        _ACTIVE.reset(token)


def _scope(db, version):
    active = _ACTIVE.get()
    if (
        active is not None
        and active.db is db
        and active.transaction is db.get_transaction()
        and version in active.versions
    ):
        return active
    return None


def workflow_version(db: Connection, version: UUID) -> VersionView:
    scoped = _scope(db, version)
    return scoped.versions[version] if scoped else get_version(db, version)


def workflow_root(db: Connection, version: UUID) -> UUID | None:
    scoped = _scope(db, version)
    return scoped.root if scoped else None
