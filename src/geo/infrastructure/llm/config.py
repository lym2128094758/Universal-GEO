"""Server-owned JSON route configuration. Secrets are resolved by environment name."""

import os
from pathlib import Path
from typing import Literal

from pydantic import Field

from geo.infrastructure.llm.adapter import Contract, Model, Task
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
        if model.is_mock and not model.external:
            adapter = MockLLMProviderAdapter(model, [])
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
