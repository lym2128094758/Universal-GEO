"""Server-owned JSON route configuration. Secrets are resolved by environment name."""

import os
from pathlib import Path
from typing import Literal

from pydantic import Field

from geo.infrastructure.llm.adapter import Contract, Model, Task
from geo.infrastructure.llm.inkstone import (
    KEY_ENV,
    MODEL_PATTERN,
    PROVIDER,
    local_config,
    official_endpoint,
)
from geo.infrastructure.llm.mock import MockLLMProviderAdapter
from geo.infrastructure.llm.openai_compat import OpenAICompatible
from geo.infrastructure.llm.router import Binding, Router


class ProviderConfig(Contract):
    model: Model
    endpoint: str | None = None
    thinking: Literal["enabled", "disabled"] | None = None
    key_env: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9_]{0,79}$")


class RoutingConfig(Contract):
    models: dict[str, ProviderConfig]
    routes: dict[Task, tuple[str, ...]]


def reload_routes(router: Router, path: Path) -> None:
    config = RoutingConfig.model_validate_json(path.read_bytes())
    router.replace(configured_routes(config))


def configured_routes(config: RoutingConfig) -> dict[Task, tuple[Binding, ...]]:
    bindings = {}
    for key, entry in config.models.items():
        model = entry.model
        if entry.key_env == KEY_ENV and model.provider != PROVIDER:
            raise ValueError(
                "Intern InkStone credentials are reserved for the official route."
            )
        if model.is_mock and not model.external:
            adapter = MockLLMProviderAdapter(model, [])
        elif model.external and model.provider == PROVIDER:
            endpoint, selected, credential = local_config()
            if (
                model.is_mock
                or entry.key_env != KEY_ENV
                or entry.thinking is not None
                or not MODEL_PATTERN.fullmatch(selected)
                or selected != model.name
                or model.catalogue_id != f"{PROVIDER}:{selected}"
                or entry.endpoint is not None
                and official_endpoint(entry.endpoint) != endpoint
            ):
                raise ValueError(
                    "Intern InkStone route requires matching reviewed configuration."
                )
            adapter = OpenAICompatible(
                model, endpoint, credential, require_reported_model=True
            )
        elif model.external and entry.endpoint and entry.key_env:
            if not model.catalogue_id:
                raise ValueError("External model requires a price catalogue entry.")
            adapter = OpenAICompatible(
                model,
                entry.endpoint,
                os.environ.get(entry.key_env, ""),
                thinking=entry.thinking,
            )
        else:
            raise ValueError("Unknown generation provider type.")
        bindings[key] = Binding(model, adapter)
    return {
        task: tuple(bindings[key] for key in keys)
        for task, keys in config.routes.items()
    }
