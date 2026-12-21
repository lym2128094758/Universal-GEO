"""WP04 request identity, transaction, and error boundary."""

import json
import os
from collections.abc import Iterator
from hmac import compare_digest
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DataError, IntegrityError, SQLAlchemyError

from geo.application.content_errors import ContentError, forbidden, invalid
from geo.infrastructure.db.session import create_db_engine, database_url
from geo.infrastructure.storage.object_store import StorageError

bearer = HTTPBearer(auto_error=False)


def tenant_identity(
    credential: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> UUID:
    """Resolve explicitly configured development bearer tokens to tenant IDs."""
    if credential is None:
        raise forbidden()
    try:
        configured = json.loads(os.getenv("GEO_DEV_TENANT_TOKENS", "{}"))
        if not isinstance(configured, dict):
            raise forbidden()
        presented = credential.credentials.encode()
        matches = [
            UUID(tenant)
            for tenant, token in configured.items()
            if isinstance(token, str)
            and len(token) >= 32
            and compare_digest(token.encode(), presented)
        ]
    except ValueError:
        raise forbidden() from None
    if len(matches) != 1:
        raise forbidden()
    return matches[0]


Tenant = Annotated[UUID, Depends(tenant_identity)]
IdempotencyKey = Annotated[
    str, Header(alias="Idempotency-Key", pattern=r"^[!-~]{1,200}$")
]


def tenant_transaction(request: Request, tenant_id: Tenant) -> Iterator[Connection]:
    configured = getattr(request.app.state, "content_engine", None)
    engine = configured
    try:
        if engine is None:
            engine = create_db_engine(database_url())
        with engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE role_prod_app")
            connection.execute(
                text("""SELECT set_config('app.current_tenant_id', :tenant, true),
                               set_config('geo.tenant_id', :tenant, true)"""),
                {"tenant": str(tenant_id)},
            )
            yield connection
    except (DataError, IntegrityError):
        raise invalid("A storage constraint rejected the request.") from None
    except SQLAlchemyError as exc:
        if getattr(getattr(exc, "orig", None), "sqlstate", None) == "42501":
            raise forbidden() from None
        raise ContentError(
            503, "ERR_DATABASE_UNAVAILABLE", "Database operation unavailable."
        ) from None
    except ValueError:
        raise ContentError(
            503, "ERR_DATABASE_UNAVAILABLE", "Database configuration unavailable."
        ) from None
    finally:
        if configured is None and engine is not None:
            engine.dispose()


Database = Annotated[Connection, Depends(tenant_transaction, scope="function")]


def install_content_errors(app: FastAPI) -> None:
    @app.exception_handler(ContentError)
    async def content_error(request: Request, exc: ContentError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status,
            content={
                "code": exc.code,
                "message": exc.message,
                "trace_id": str(uuid4()),
            },
        )

    @app.exception_handler(RequestValidationError)
    async def request_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Validation details can contain submitted article bodies.
        return await content_error(request, invalid())

    @app.exception_handler(StorageError)
    async def retention_error(request: Request, exc: StorageError) -> JSONResponse:
        return await content_error(
            request,
            ContentError(
                409,
                "ERR_GATE_BLOCKED",
                "Object storage or retention verification failed.",
            ),
        )
