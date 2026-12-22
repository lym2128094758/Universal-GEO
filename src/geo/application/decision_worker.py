"""Run accepted decision jobs in a fresh tenant-scoped transaction."""

import logging
from uuid import UUID

from pydantic import RootModel
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from geo.application.content_errors import ContentError
from geo.decision.models import DecisionRequest
from geo.decision.scheme_zero import plan
from geo.infrastructure.db.repos.decision_repo import get_ticket, persist, settle_ticket
from geo.infrastructure.db.session import create_db_engine, database_url
from geo.infrastructure.storage.config import open_store

log = logging.getLogger(__name__)


def work_on_decision(configured: Engine | None, tenant: UUID, run: UUID) -> None:
    engine = configured if configured is not None else create_db_engine(database_url())
    try:
        with engine.begin() as db:
            db.exec_driver_sql("SET LOCAL ROLE role_prod_app")
            db.execute(
                text("""SELECT set_config('geo.tenant_id',:tenant,true),
                    set_config('app.current_tenant_id',:tenant,true)"""),
                {"tenant": str(tenant)},
            )
            ticket = get_ticket(db, tenant, run, lock=True)
            if ticket["status"] != "QUEUED":
                return
            request = DecisionRequest.model_validate(ticket["request_jsonb"])
            try:
                result = plan(db, open_store(tenant), tenant, request)
            except ContentError as exc:
                settle_ticket(db, run, "REJECTED", exc.code)
                return
            result.update(decision_id=str(run), trace_id=str(ticket["trace_id"]))
            persist(db, RootModel(result).model_dump(mode="json"))
            settle_ticket(db, run, "DECIDED")
    except (SQLAlchemyError, ValueError):
        # The atomic transaction left the ticket queued. The same idempotency key can retry it.
        log.warning("WP10 decision remains queued after a worker error")
    finally:
        if configured is None:
            engine.dispose()
