from uuid import UUID

import pytest
from sqlalchemy.exc import IntegrityError


def test_postgres_rejects_version_changes_and_duplicate_number(wp04) -> None:
    response = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(wp04.project()),
        headers=wp04.headers("original"),
    )
    assert response.status_code == 201
    article = response.json()["article"]
    version_id = UUID(article["version_id"])
    with wp04.db.begin() as db:
        run = db.exec_driver_sql
        for query in (
            "UPDATE geo_core.article_versions SET content_markdown='changed' WHERE version_id=%s",
            "DELETE FROM geo_core.article_versions WHERE version_id=%s",
            "UPDATE geo_core.retained_article_objects SET raw_content_length=1 WHERE article_version_id=%s",
        ):
            with pytest.raises(IntegrityError) as err, db.begin_nested():
                run(query, (version_id,))
            assert err.value.orig.sqlstate == "23514"
        with pytest.raises(IntegrityError) as err, db.begin_nested():
            run(
                """INSERT INTO geo_core.article_versions
                 (tenant_id, source_article_id, origin_type, version_num, content_markdown)
                 SELECT tenant_id, source_article_id, origin_type, version_num, 'changed'
                 FROM geo_core.article_versions WHERE version_id=%s""",
                (version_id,),
            )
        assert err.value.orig.sqlstate == "23505"
