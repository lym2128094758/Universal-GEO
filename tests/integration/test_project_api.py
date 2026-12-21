from uuid import uuid4

from sqlalchemy import text


def test_project_create_list_detail_update_and_links(wp04) -> None:
    with wp04.db.begin() as db:
        brand = db.scalar(
            text(
                "INSERT INTO geo_core.brands(tenant_id,brand_name) VALUES (:tenant,'fixture') RETURNING brand_id"
            ),
            {"tenant": wp04.tenants[0]},
        )
        product = db.scalar(
            text("""INSERT INTO geo_core.products_services(tenant_id,brand_id,product_name)
                    VALUES (:tenant,:brand,'fixture') RETURNING product_id"""),
            {"tenant": wp04.tenants[0], "brand": brand},
        )
    payload = {
        "name": "fixture",
        "description": "details",
        "business_type": "services",
        "industry_id": "education",
        "product_id": str(product),
        "target_platform_ids": ["deepseek"],
        "project_config": {"language": "zh"},
    }
    created = wp04.client.post("/projects", json=payload, headers=wp04.headers("new"))
    assert created.status_code == 201, created.json()
    project = created.json()
    assert project["tenant_id"] == str(wp04.tenants[0])
    assert project["brand_id"] == str(brand)
    assert project["description"] == "details"
    assert project["created_at"].endswith("Z")
    assert wp04.client.get("/projects", headers=wp04.headers()).json() == [project]
    path = f"/projects/{project['project_id']}"
    assert wp04.client.get(path, headers=wp04.headers()).json() == project
    changed = wp04.client.patch(
        path, json={"status": "archived"}, headers=wp04.headers("patch")
    )
    assert changed.status_code == 200, changed.json()
    assert changed.json()["status"] == "archived"
    assert changed.json()["updated_at"] > project["updated_at"]


def test_project_idempotency_and_errors(wp04) -> None:
    payload = {"name": "fixture"}
    headers = wp04.headers("repeat")
    first = wp04.client.post("/projects", json=payload, headers=headers)
    second = wp04.client.post("/projects", json=payload, headers=headers)
    assert (first.status_code, second.status_code) == (201, 201)
    assert first.json() == second.json()
    conflict = wp04.client.post("/projects", json={"name": "changed"}, headers=headers)
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "ERR_IDEMPOTENCY_CONFLICT"
    missing = wp04.client.post("/projects", json={}, headers=wp04.headers("invalid"))
    assert missing.status_code == 422
    assert set(missing.json()) == {"code", "message", "trace_id"}
    assert missing.json()["code"] == "ERR_SCHEMA_INVALID"
    assert wp04.client.get("/projects/bad", headers=wp04.headers()).status_code == 422
    assert (
        wp04.client.get(f"/projects/{uuid4()}", headers=wp04.headers()).status_code
        == 403
    )
    assert (
        wp04.client.post("/projects", json=payload, headers=wp04.headers()).status_code
        == 422
    )


def test_project_rejects_foreign_brand(wp04) -> None:
    with wp04.db.begin() as db:
        brand = db.scalar(
            text(
                "INSERT INTO geo_core.brands (tenant_id,brand_name) VALUES (:tenant,'fixture') RETURNING brand_id"
            ),
            {"tenant": wp04.tenants[1]},
        )
    result = wp04.client.post(
        "/projects",
        json={"name": "fixture", "brand_id": str(brand)},
        headers=wp04.headers("forbidden-brand"),
    )
    assert result.status_code == 403
    assert result.json()["code"] == "ERR_TENANT_FORBIDDEN"
    assert wp04.client.get("/projects", headers=wp04.headers()).json() == []
