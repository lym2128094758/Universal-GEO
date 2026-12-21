from uuid import UUID

import pytest
from sqlalchemy.exc import IntegrityError


def test_cross_tenant_p0_snapshot_and_parent_are_denied(wp04) -> None:
    own_project = wp04.project()
    foreign_project = wp04.project(tenant=1)
    own = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(own_project),
        headers=wp04.headers("a"),
    ).json()["article"]
    foreign = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(foreign_project),
        headers=wp04.headers("b", tenant=1),
    ).json()["article"]
    path = f"/article-versions/{foreign['version_id']}"
    for url in (path, path + "/integrity"):
        result = wp04.client.get(url, headers=wp04.headers())
        assert result.status_code == 403
    rejected = wp04.client.post(
        path + "/snapshots",
        json={
            "raw_html": "<p>fixture</p>",
            "captured_at": "2026-01-01T00:00:00Z",
            "source_uri": "fixture:raw",
        },
        headers=wp04.headers("snapshot"),
    )
    assert rejected.status_code == 403
    rejected = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(
            own_project,
            article_id=own["source_article_id"],
            parent_version_id=foreign["version_id"],
            content="foreign parent",
        ),
        headers=wp04.headers("foreign-parent"),
    )
    assert rejected.status_code == 403
    with wp04.db.begin() as db:
        run = db.exec_driver_sql
        assert run(
            "SELECT NULLIF(current_setting('geo.tenant_id', true), '') IS NULL"
        ).scalar_one()
        run("SET LOCAL ROLE role_prod_app")
        run("SELECT set_config('geo.tenant_id',%s,true)", (str(wp04.tenants[0]),))
        assert run(
            "SELECT tenant_id FROM geo_core.retained_article_objects"
        ).scalars().all() == [wp04.tenants[0]]
        with pytest.raises(IntegrityError) as err, db.begin_nested():
            run(
                """INSERT INTO geo_core.lineage_edges
                (tenant_id, src_entity_type, src_entity_id, dst_entity_type, dst_entity_id, relation_type)
                VALUES (%s,'article_version',%s,'article_version',%s,'VERSION_PARENT')""",
                (wp04.tenants[0], UUID(foreign["version_id"]), UUID(own["version_id"])),
            )
        assert err.value.orig.sqlstate == "23514"
