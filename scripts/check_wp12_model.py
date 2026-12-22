"""Inspect a trusted DeepSeek route. Only an explicit, preauthorized smoke may dispatch."""

import argparse
import json
import os
import socket
import ssl
from pathlib import Path
from uuid import UUID

from sqlalchemy import text

from geo.generation.generation_models import LLMControlledEditResponse
from geo.infrastructure.db.session import create_db_engine, database_url
from geo.infrastructure.llm.adapter import LLMRequest, Model, ModelError
from geo.infrastructure.llm.authorization import Authorization
from geo.infrastructure.llm.budget import BudgetLedger, tenant_connection
from geo.infrastructure.llm.config import RoutingConfig, reload_routes
from geo.infrastructure.llm.mock import MockLLMProviderAdapter
from geo.infrastructure.llm.router import Binding, ModelGateway, RetryPolicy, Router

OFFICIAL_ENDPOINT = "https://api.deepseek.com"


def readiness(args) -> dict:
    if args.tls_only:
        with (
            socket.create_connection(("api.deepseek.com", 443), timeout=8) as conn,
            ssl.create_default_context().wrap_socket(
                conn, server_hostname="api.deepseek.com"
            ) as tls,
        ):
            return {"tls": "PASS", "protocol": tls.version(), "api_called": False}
    info = {
        "route_configured": False,
        "credential_present": False,
        "approved_envelope": False,
        "active_price": False,
        "defined_budget_caps": False,
        "api_called": False,
    }
    if not args.config:
        return info
    config = RoutingConfig.model_validate_json(args.config.read_bytes())
    names = config.routes.get("generation", ())
    if len(names) != 1:
        raise ValueError("Use a single generation route for the isolated smoke.")
    entry = config.models[names[0]]
    model = entry.model
    if (
        not model.external
        or model.is_mock
        or model.provider != "deepseek"
        or entry.endpoint is None
        or entry.endpoint.rstrip("/") != OFFICIAL_ENDPOINT
        or not entry.key_env
        or not model.catalogue_id
    ):
        raise ValueError(
            "The route must be an explicitly catalogued official DeepSeek endpoint."
        )
    info["route_configured"] = True
    info["credential_present"] = bool(os.getenv(entry.key_env))
    placeholders = any(
        v.startswith("REPLACE_WITH_")
        for v in (model.name, model.config_version, model.catalogue_id)
    )
    info["placeholder_values"] = placeholders
    info["thinking"] = entry.thinking
    info["json_mode"] = model.capabilities.json_mode
    info["model"] = model.name
    info["snapshot_policy"] = model.capabilities.snapshot
    if not args.envelope or not args.tenant:
        return info
    if placeholders:
        raise ValueError("Replace example IDs with approved values.")
    request = LLMRequest.model_validate_json(args.envelope.read_bytes())
    if (
        request.task_type != "generation"
        or request.model != model.name
        or not request.material_ids
        or request.schema_version != "1.0"
        or request.max_tokens > 1024
    ):
        raise ValueError(
            "Use a schema-bound generation envelope with subject materials and a bounded output."
        )
    tenant = UUID(args.tenant)
    engine = create_db_engine(database_url())
    try:
        auth = Authorization(engine)
        auth.check(
            tenant, request, model, LLMControlledEditResponse.model_json_schema()
        )
        info["approved_envelope"] = True
        with tenant_connection(engine, tenant) as db:
            info["active_price"] = bool(
                db.scalar(
                    text("""
                SELECT EXISTS(SELECT 1 FROM geo_core.llm_prices p
                  JOIN geo_core.llm_models m ON p.model_id=m.llm_model_id
                  WHERE m.llm_model_id=:model AND m.provider_name=:provider AND NOT p.is_test
                    AND p.effective_at<=now() AND (p.expires_at IS NULL OR p.expires_at>now()))
            """),
                    {"model": model.catalogue_id, "provider": model.provider},
                )
            )
            info["defined_budget_caps"] = bool(
                db.scalar(
                    text("""
                SELECT EXISTS(SELECT 1 FROM geo_core.llm_budget_limits
                  WHERE tenant_id=:tenant AND NOT is_mock AND daily_cny>0 AND monthly_cny>0 AND task_cny>0)
            """),
                    {"tenant": tenant},
                )
            )
        if args.dispatch_paid_once:
            if not all(
                info[k]
                for k in ("credential_present", "active_price", "defined_budget_caps")
            ):
                raise ValueError(
                    "Credential, active price and approved budget are all required."
                )
            mock = Model(
                provider="mock",
                name="bootstrap",
                config_version="bootstrap",
                is_mock=True,
            )
            router = Router(
                {"generation": (Binding(mock, MockLLMProviderAdapter(mock, [])),)}
            )
            reload_routes(router, args.config)
            gateway = ModelGateway(
                router,
                auth,
                BudgetLedger(engine),
                policies={
                    "generation": RetryPolicy(
                        timeout=12,
                        total_timeout=15,
                        network_attempts=1,
                        total_attempts=1,
                    )
                },
            )
            response, _ = gateway.structured(tenant, request, LLMControlledEditResponse)
            info |= {
                "api_called": True,
                "returned_snapshot_present": bool(response.model_snapshot_id),
            }
    finally:
        engine.dispose()
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--envelope", type=Path)
    parser.add_argument("--tenant")
    parser.add_argument("--tls-only", action="store_true")
    parser.add_argument("--dispatch-paid-once", action="store_true")
    options = parser.parse_args()
    if options.dispatch_paid_once and (
        not all((options.config, options.envelope, options.tenant)) or options.tls_only
    ):
        parser.error("Dispatch requires --config, --envelope and --tenant.")
    try:
        print(json.dumps(readiness(options), ensure_ascii=True))
    except ModelError as exc:
        raise SystemExit(exc.code) from None
    except (ValueError, OSError):
        raise SystemExit(
            "Model readiness check failed; verify trusted configuration and authorization."
        ) from None
