from uuid import UUID

import pytest
from sqlalchemy.exc import IntegrityError


def test_generated_derivatives_cannot_be_classified_or_written_as_fact(wp04, reviews):
    project = wp04.project()
    root = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(project),
        headers=wp04.headers("source"),
    ).json()["article"]
    with wp04.db.begin() as db:
        parent = UUID(root["version_id"])
        for number, origin in ((1, "system_generated"), (2, "human_edited")):
            parent = db.exec_driver_sql(
                """
                INSERT INTO geo_core.article_versions
                  (tenant_id,source_article_id,parent_version_id,origin_type,version_num,content_markdown)
                VALUES (%s,%s,%s,%s,%s,'fixture derivative') RETURNING version_id
            """,
                (
                    wp04.tenants[0],
                    UUID(root["source_article_id"]),
                    parent,
                    origin,
                    number,
                ),
            ).scalar_one()
    rejected = wp04.client.post(
        "/materials",
        json={
            "project_id": project["project_id"],
            "article_version_id": str(parent),
            "zone_type": "fact",
            "corpus_zone": "fact",
            "source_tier": "B",
            "origin_ref": "fixture:generated",
            "tier_basis": "fixture",
            "allow_production_use": True,
        },
        headers=reviews("generated"),
    )
    assert rejected.status_code == 422 and "Generated" in rejected.json()["message"]
    with wp04.db.begin() as db:
        db.exec_driver_sql("SET LOCAL ROLE role_prod_app")
        db.exec_driver_sql(
            "SELECT set_config('geo.tenant_id',%s,true)", (str(wp04.tenants[0]),)
        )
        with pytest.raises(IntegrityError) as error, db.begin_nested():
            db.exec_driver_sql(
                """
                INSERT INTO geo_core.factual_claims(tenant_id,source_material_id,entity_key,claim_text,source_tier,valid_period)
                VALUES (%s,%s,'fixture','fixture','B',tstzrange(now(),NULL,'[)'))
            """,
                (wp04.tenants[0], parent),
            )
        assert error.value.orig.sqlstate == "23514"
