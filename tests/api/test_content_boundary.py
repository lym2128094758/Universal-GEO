from uuid import UUID

from fastapi.testclient import TestClient

from geo.api.main import create_app


def test_content_endpoints_deny_missing_identity_without_database() -> None:
    client = TestClient(create_app(lambda: True))
    response = client.get("/projects")
    assert response.status_code == 403
    assert response.json()["code"] == "ERR_TENANT_FORBIDDEN"
    assert UUID(response.json()["trace_id"])
    assert client.get("/system/health").json() == {"database": "up"}


def test_article_openapi_lists_supported_submission_formats() -> None:
    schema = create_app(lambda: True).openapi()
    formats = schema["paths"]["/articles/import"]["post"]["requestBody"]["content"]
    assert set(formats) == {
        "application/json",
        "text/plain",
        "text/markdown",
        "text/html",
    }
