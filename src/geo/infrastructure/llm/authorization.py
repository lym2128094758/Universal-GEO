"""Resolve authorization from the database immediately before each dispatch."""

import hashlib
import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine

from geo.infrastructure.llm.adapter import LLMRequest, Model, ModelError
from geo.infrastructure.llm.budget import tenant_connection
from geo.infrastructure.llm.inkstone import PROVIDER


def request_fingerprint(request: LLMRequest, model: Model, schema: dict | None) -> str:
    envelope = request.model_dump(
        mode="json", exclude={"trace_id", "generation_run_id"}
    )
    body = json.dumps(
        {
            "request": envelope,
            "model": model.name,
            "config": model.config_version,
            "schema": schema,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(body.encode()).hexdigest()


class Authorization:
    """Instantiate from a server-owned engine and pass a resolved tenant, never a body field."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def check(
        self, tenant: UUID, request: LLMRequest, model: Model, schema: dict | None
    ) -> None:
        params = {
            "tenant": tenant,
            "project": request.project_id,
            "provider": model.provider,
            "fingerprint": request_fingerprint(request, model, schema),
            "materials": sorted(set(request.material_ids)),
        }
        with tenant_connection(self.engine, tenant) as db:
            if model.provider == PROVIDER and not request.material_ids:
                raise ModelError("ERR_TENANT_FORBIDDEN")
            if not db.scalar(
                text("""
                SELECT EXISTS(SELECT 1 FROM geo_core.content_portfolios
                    WHERE tenant_id=:tenant AND portfolio_id=:project)
            """),
                params,
            ):
                raise ModelError("ERR_TENANT_FORBIDDEN")
            if not model.external:
                return
            allowed = db.scalar(
                text("""
                SELECT EXISTS (
                    SELECT 1 FROM geo_core.llm_external_grants g
                    JOIN geo_core.tenants t ON t.tenant_id=g.tenant_id
                    WHERE g.tenant_id=:tenant AND g.project_id=:project AND g.provider=:provider
                      AND g.request_sha256=:fingerprint AND g.redacted AND g.revoked_at IS NULL
                      AND g.expires_at>statement_timestamp() AND t.allow_external_llm
                      AND g.material_ids @> CAST(:materials AS uuid[])
                      AND g.material_ids <@ CAST(:materials AS uuid[])
                ) AND (
                    SELECT count(*) FROM geo_core.active_materials m
                    WHERE m.tenant_id=:tenant AND m.project_id=:project AND m.corpus_zone<>'research'
                      AND m.material_id=ANY(CAST(:materials AS uuid[]))
                      AND NOT EXISTS (SELECT 1 FROM geo_core.restricted_material_versions r
                         WHERE r.tenant_id=m.tenant_id AND r.version_id=m.article_version_id)
                )=cardinality(CAST(:materials AS uuid[]))
            """),
                params,
            )
            if not allowed:
                raise ModelError("ERR_TENANT_FORBIDDEN")
