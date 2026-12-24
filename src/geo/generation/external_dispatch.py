"""Explicitly enabled WP12 external route. Only configuration can name providers."""

import os
from pathlib import Path
from uuid import UUID

from geo.generation.patch_engine import fail
from geo.infrastructure.llm.authorization import Authorization
from geo.infrastructure.llm.budget import BudgetLedger
from geo.infrastructure.llm.config import RoutingConfig, configured_routes
from geo.infrastructure.llm.inkstone import PROVIDER
from geo.infrastructure.llm.openai_compat import OpenAICompatible
from geo.infrastructure.llm.router import ModelGateway, RetryPolicy, Router


def external_gateway(engine, tenant: UUID, project: UUID) -> ModelGateway:
    config_path = os.getenv("GEO_WP12_EXTERNAL_CONFIG")
    scope = f"{tenant}/{project}"
    allowed = os.getenv("GEO_WP12_EXTERNAL_PROJECTS", "").split(",")
    if not config_path or scope not in allowed:
        raise fail(
            "ERR_GENERATION_PROVIDER_FORBIDDEN", "External generation is disabled."
        )
    path = Path(config_path)
    config = RoutingConfig.model_validate_json(path.read_bytes())
    names = config.routes.get("generation", ())
    if (
        set(config.routes) != {"generation"}
        or len(names) != 1
        or set(config.models) != set(names)
    ):
        raise fail(
            "ERR_GENERATION_PROVIDER_FORBIDDEN", "Use one approved generation route."
        )
    entry = config.models[names[0]]
    deepseek = (
        entry.model.provider == "deepseek"
        and (entry.endpoint or "").rstrip("/") == "https://api.deepseek.com"
        and entry.model.capabilities.json_mode == "object"
    )
    inkstone = (
        entry.model.provider == PROVIDER
        and entry.model.capabilities.json_mode in {"prompt", "object"}
    )
    if not (
        entry.model.external and not entry.model.is_mock and (deepseek or inkstone)
    ):
        raise fail(
            "ERR_GENERATION_PROVIDER_FORBIDDEN", "Invalid external generation route."
        )
    try:
        router = Router(configured_routes(config))
    except ValueError:
        raise fail(
            "ERR_GENERATION_PROVIDER_FORBIDDEN", "Invalid external generation route."
        ) from None
    return ModelGateway(
        router,
        Authorization(engine),
        BudgetLedger(engine),
        policies={"generation": RetryPolicy(network_attempts=2, total_attempts=2)},
    )


def external_binding(gateway: ModelGateway, request):
    choices = gateway.router.snapshot(request)
    if len(choices) != 1:
        raise fail("ERR_GENERATION_PROVIDER_FORBIDDEN", "External route is ambiguous.")
    binding = choices[0]
    if (
        type(binding.adapter) is not OpenAICompatible
        or not binding.model.external
        or binding.model.is_mock
        or binding.model != binding.adapter.model
    ):
        raise fail(
            "ERR_GENERATION_PROVIDER_FORBIDDEN", "The external adapter is unavailable."
        )
    return binding
