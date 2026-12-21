import json
import secrets
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

from geo.api.main import create_app


@dataclass(frozen=True)
class Environment:
    client: TestClient
    db: Engine
    tenants: tuple[UUID, UUID]
    tokens: tuple[str, str]

    def headers(self, key: str | None = None, *, tenant: int = 0) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self.tokens[tenant]}"}
        if key:
            headers["Idempotency-Key"] = key
        return headers

    def project(self, *, tenant: int = 0) -> dict:
        result = self.client.post(
            "/projects",
            json={"name": "fixture"},
            headers=self.headers("project", tenant=tenant),
        )
        assert result.status_code == 201, result.json()
        return result.json()

    def import_data(self, project: dict, **fields: object) -> dict:
        return {
            "project_id": project["project_id"],
            "title": "fixture",
            "input_format": "text",
            "content": "fixture original text",
            **fields,
        }


@pytest.fixture
def wp04(
    db: Engine, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[Environment]:
    monkeypatch.setenv("GEO_OBJECT_STORE", "local")
    monkeypatch.setenv("GEO_OBJECT_ROOT", str(tmp_path / "objects"))
    command.upgrade(Config("alembic.ini"), "head")
    with db.begin() as connection:
        tenant_a, tenant_b = (
            connection.exec_driver_sql(
                "INSERT INTO geo_core.tenants(tenant_name) VALUES ('fixture A'),('fixture B') RETURNING tenant_id"
            )
            .scalars()
            .all()
        )
    tokens = (secrets.token_urlsafe(32), secrets.token_urlsafe(32))
    monkeypatch.setenv(
        "GEO_DEV_TENANT_TOKENS",
        json.dumps({str(tenant_a): tokens[0], str(tenant_b): tokens[1]}),
    )
    app = create_app(lambda: True)
    app.state.content_engine = db
    with TestClient(app) as client:
        yield Environment(client, db, (tenant_a, tenant_b), tokens)


@pytest.fixture
def knowledge(wp04):
    """Bind the same role and transaction-local tenant settings as the API."""
    from contextlib import contextmanager

    from geo.application.embedding import MockEmbedding
    from geo.application.knowledge import KnowledgeService
    from geo.infrastructure.storage.config import open_store

    @contextmanager
    def service(tenant: int = 0, provider=None):
        tenant_id = wp04.tenants[tenant]
        with wp04.db.begin() as db:
            db.exec_driver_sql("SET LOCAL ROLE role_prod_app")
            db.exec_driver_sql(
                "SELECT set_config('geo.tenant_id', %s, true), set_config('app.current_tenant_id', %s, true)",
                (str(tenant_id), str(tenant_id)),
            )
            yield KnowledgeService(
                db, tenant_id, open_store(tenant_id), provider or MockEmbedding()
            )

    return service


@pytest.fixture
def reviews(wp04, monkeypatch):
    review_secret = secrets.token_urlsafe(32)
    monkeypatch.setenv(
        "GEO_DEV_MATERIAL_REVIEWERS",
        json.dumps(
            {
                str(wp04.tenants[0]): {
                    "actor": "fixture-reviewer",
                    "token": review_secret,
                },
            }
        ),
    )

    def headers(key="fixture"):
        return wp04.headers(key) | {"X-GEO-Review-Token": review_secret}

    return headers
