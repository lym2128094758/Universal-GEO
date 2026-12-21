import pytest
from sqlalchemy.exc import ProgrammingError


def test_tenant_isolation_at_http_and_postgresql(wp04) -> None:
    mine = wp04.project()
    other = wp04.project(tenant=1)
    data = wp04.import_data(other)
    result = wp04.client.post(
        "/articles/import", json=data, headers=wp04.headers("source", tenant=1)
    )
    assert result.status_code == 201, result.json()
    article = result.json()["article"]

    assert wp04.client.get("/projects", headers=wp04.headers()).json() == [mine]
    assert wp04.client.get("/articles", headers=wp04.headers()).json() == []
    for path in (
        f"/projects/{other['project_id']}",
        f"/articles/{article['source_article_id']}",
        f"/article-versions/{article['version_id']}",
    ):
        response = wp04.client.get(path, headers=wp04.headers())
        assert response.status_code == 403
        assert response.json()["code"] == "ERR_TENANT_FORBIDDEN"

    response = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(
            mine, article_id=article["source_article_id"], content="fixture edit"
        ),
        headers=wp04.headers("foreign"),
    )
    assert response.status_code == 403
    deny_write = wp04.client.patch(
        f"/projects/{other['project_id']}",
        json={"name": "changed"},
        headers=wp04.headers("foreign-patch"),
    )
    assert deny_write.status_code == 403

    own_response = wp04.client.post(
        "/articles/import", json=wp04.import_data(mine), headers=wp04.headers("source")
    )
    assert (
        own_response.status_code == 201
        and own_response.json()["article"]["tenant_id"] == mine["tenant_id"]
    )

    no_identity = wp04.client.post(
        "/projects",
        json={"name": "fixture"},
        headers={"X-Tenant-ID": other["tenant_id"], "Idempotency-Key": "spoof"},
    )
    assert no_identity.status_code == 403
    assert no_identity.json()["code"] == "ERR_TENANT_FORBIDDEN"

    with wp04.db.begin() as connection:
        run = connection.exec_driver_sql
        assert run(
            """SELECT NULLIF(current_setting('geo.tenant_id', true), '') IS NULL
                   AND NULLIF(current_setting('app.current_tenant_id', true), '') IS NULL"""
        ).scalar_one()
        run("SET LOCAL ROLE role_prod_app")
        assert run("SELECT count(*) FROM geo_core.source_articles").scalar_one() == 0
        run("SELECT set_config('geo.tenant_id', %s, true)", (mine["tenant_id"],))
        assert run(
            "SELECT tenant_id FROM geo_core.source_articles"
        ).scalars().all() == [wp04.tenants[0]]
        with pytest.raises(ProgrammingError) as denied, connection.begin_nested():
            run(
                "UPDATE geo_core.source_articles SET title='changed' WHERE source_article_id=%s",
                (article["source_article_id"],),
            )
        assert denied.value.orig.sqlstate == "42501"
