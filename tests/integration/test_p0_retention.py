import os
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from geo.document_processing.retention import P0Record


def test_storage_failure_rolls_back_all_import_rows(
    wp04, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    project = wp04.project()
    invalid_root = tmp_path / "unusable"
    invalid_root.write_text("fixture")
    monkeypatch.setenv("GEO_OBJECT_ROOT", str(invalid_root))
    answer = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(project),
        headers=wp04.headers("bad-store"),
    )
    assert answer.status_code == 409 and answer.json()["code"] == "ERR_GATE_BLOCKED"
    with wp04.db.connect() as db:
        for table in (
            "source_articles",
            "article_versions",
            "retained_article_objects",
        ):
            assert (
                db.exec_driver_sql(
                    f"SELECT count(*) FROM geo_core.{table}"
                ).scalar_one()
                == 0
            )


def test_missing_manifest_or_tampered_payload_fails_verification(wp04) -> None:
    project = wp04.project()
    answer = wp04.client.post(
        "/articles/import", json=wp04.import_data(project), headers=wp04.headers("new")
    )
    article = answer.json()["article"]
    path = f"/article-versions/{article['version_id']}/integrity"
    retained = wp04.client.get(path, headers=wp04.headers()).json()["retention"]
    for field in (
        "raw_object_uri",
        "content_sha256",
        "root_family_id",
        "source_article_id",
        "version_num",
        "input_format",
    ):
        with pytest.raises(ValidationError):
            P0Record.model_validate(
                {key: value for key, value in retained.items() if key != field}
            )

    with pytest.raises(IntegrityError) as err, wp04.db.begin() as db:
        db.exec_driver_sql("""
           INSERT INTO geo_core.article_versions
             (tenant_id, source_article_id, parent_version_id, origin_type, version_num, content_markdown, structured_meta)
           SELECT tenant_id,source_article_id,version_id,'human_edited',1,'fixture','{"retention_schema":"1"}'
           FROM geo_core.article_versions
        """)
    assert err.value.orig.sqlstate == "23514"

    local = Path(os.environ["GEO_OBJECT_ROOT"]) / retained[
        "raw_object_uri"
    ].removeprefix("geo-local://")
    (local / "payload").write_bytes(b"tampered")
    rejected = wp04.client.get(path, headers=wp04.headers())
    assert rejected.status_code == 409 and rejected.json()["code"] == "ERR_GATE_BLOCKED"
