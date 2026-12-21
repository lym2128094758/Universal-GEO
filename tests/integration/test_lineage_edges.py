from uuid import UUID

import pytest
from sqlalchemy.exc import IntegrityError


def test_revision_auto_writes_one_immutable_parent_edge(wp04) -> None:
    project = wp04.project()
    original = wp04.client.post(
        "/articles/import", json=wp04.import_data(project), headers=wp04.headers("a")
    ).json()["article"]
    data = wp04.import_data(
        project, article_id=original["source_article_id"], content="fixture revision"
    )
    result = wp04.client.post("/articles/import", json=data, headers=wp04.headers("b"))
    assert result.status_code == 201
    revised = result.json()["article"]
    assert revised["lineage"][0]["parent_version_id"] == original["version_id"]
    assert revised["lineage"][0]["child_version_id"] == revised["version_id"]
    assert (
        wp04.client.post(
            "/articles/import", json=data, headers=wp04.headers("duplicate")
        ).status_code
        == 200
    )
    with wp04.db.begin() as db:
        run = db.exec_driver_sql
        child = UUID(revised["version_id"])
        assert (
            run(
                "SELECT count(*) FROM geo_core.lineage_edges WHERE dst_entity_id=%s",
                (child,),
            ).scalar_one()
            == 1
        )
        with pytest.raises(IntegrityError), db.begin_nested():
            run("DELETE FROM geo_core.lineage_edges WHERE dst_entity_id=%s", (child,))
        with pytest.raises(IntegrityError), db.begin_nested():
            run(
                """INSERT INTO geo_core.lineage_edges
                 (src_entity_type,src_entity_id,dst_entity_type,dst_entity_id,relation_type,tenant_id)
                 VALUES ('article_version',%s,'article_version',%s,'VERSION_PARENT',%s)""",
                (child, child, wp04.tenants[0]),
            )
