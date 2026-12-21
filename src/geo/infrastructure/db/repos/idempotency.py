"""Atomic per-tenant write replay and request fingerprints."""

import json
from collections.abc import Callable
from hashlib import sha256
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application.content_errors import ContentError

KEY = (
    "tenant_id=:tenant_id AND operation=:operation AND idempotency_key=:idempotency_key"
)


def replayable_write(
    db: Connection,
    tenant_id: UUID,
    operation: str,
    key: str,
    payload: BaseModel,
    write: Callable[[], tuple[int, BaseModel]],
) -> tuple[int, dict]:
    body = json.dumps(
        payload.model_dump(mode="json", exclude_unset=True),
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    params = {
        "tenant_id": tenant_id,
        "operation": operation,
        "idempotency_key": key,
        "request_sha256": sha256(body.encode()).hexdigest(),
    }
    reserved = db.scalar(
        text("""INSERT INTO geo_core.project_write_requests
                (tenant_id, operation, idempotency_key, request_sha256)
                VALUES (:tenant_id, :operation, :idempotency_key, :request_sha256)
                ON CONFLICT DO NOTHING RETURNING idempotency_key"""),
        params,
    )
    if reserved is None:
        previous = db.execute(
            text(f"""SELECT request_sha256, response_jsonb, http_status
                     FROM geo_core.project_write_requests WHERE {KEY}"""),
            params,
        ).one()
        if previous.request_sha256 != params["request_sha256"]:
            raise ContentError(
                409,
                "ERR_IDEMPOTENCY_CONFLICT",
                "Idempotency key was used for another payload.",
            )
        return previous.http_status, previous.response_jsonb

    status, result = write()
    response = result.model_dump(mode="json")
    db.execute(
        text(f"""UPDATE geo_core.project_write_requests
                 SET response_jsonb=CAST(:response AS jsonb), http_status=:status WHERE {KEY}"""),
        {**params, "response": json.dumps(response), "status": status},
    )
    return status, response
