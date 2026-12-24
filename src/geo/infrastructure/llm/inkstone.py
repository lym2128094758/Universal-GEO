"""Intern InkStone's documented Chat Completions transport boundary."""

import os
import re

import httpx

from geo.infrastructure.llm.adapter import ModelError

PROVIDER = "intern_inkstone"
BASE_URL = "https://discovery-api.intern-ai.org.cn/v1"
KEY_ENV = "GEO_INTERN_API_KEY"
PILOT_MODEL = "deepseek-v4.1-flash-1214"
MODEL_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}")


def official_endpoint(value: str) -> str:
    if value.rstrip("/") != BASE_URL:
        raise ValueError(
            "Intern InkStone credentials require the official HTTPS v1 endpoint."
        )
    return BASE_URL


def local_config() -> tuple[str, str, str]:
    base = official_endpoint(os.environ.get("GEO_INTERN_BASE_URL", BASE_URL))
    model = os.environ.get("GEO_INTERN_MODEL", "")
    return base, model, os.environ.get(KEY_ENV, "").strip()


def list_models(
    *, confirmed_no_charge: bool, client: httpx.Client | None = None
) -> tuple[str, ...]:
    """Run metadata only after separate confirmation that it is free."""
    if not confirmed_no_charge:
        raise ModelError("ERR_INTERN_MODEL_LIST_PRICE_UNCONFIRMED")
    base, _, credential = local_config()
    if not credential:
        raise ModelError("ERR_INTERN_CREDENTIAL_MISSING")
    try:
        if client is None:
            with httpx.Client(trust_env=False, follow_redirects=False) as own:
                return _list(own, base, credential)
        return _list(client, base, credential)
    except httpx.HTTPError:
        raise ModelError("ERR_INTERN_MODEL_LIST_TRANSPORT") from None


def _list(client: httpx.Client, base: str, credential: str) -> tuple[str, ...]:
    response = client.get(
        base + "/models",
        headers={"Authorization": f"Bearer {credential}"},
        timeout=15,
        follow_redirects=False,
    )
    if response.status_code != 200:
        raise ModelError(f"ERR_INTERN_MODEL_LIST_HTTP_{response.status_code}")
    try:
        models = response.json()["data"]
        if not isinstance(models, list):
            raise TypeError("Invalid model collection.")
        ids = [row["id"] for row in models]
        if any(
            not isinstance(identifier, str)
            or not MODEL_PATTERN.fullmatch(identifier)
            or credential in identifier
            for identifier in ids
        ):
            raise ValueError()
        return tuple(sorted(set(ids)))
    except (KeyError, TypeError, ValueError):
        raise ModelError("ERR_INTERN_MODEL_LIST_RESPONSE") from None
