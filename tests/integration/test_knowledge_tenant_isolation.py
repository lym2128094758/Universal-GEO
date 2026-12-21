from uuid import UUID

import pytest
from sqlalchemy.exc import ProgrammingError

from geo.application.content_errors import ContentError


def test_knowledge_projects_tenants_and_job_updates(wp04, knowledge) -> None:
    a = wp04.project()
    b = wp04.project(tenant=1)
    another = wp04.client.post(
        "/projects", json={"name": "another"}, headers=wp04.headers("another")
    ).json()
    project_a, project_b = UUID(a["project_id"]), UUID(b["project_id"])
    other_project = UUID(another["project_id"])
    outside = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(another),
        headers=wp04.headers("outside"),
    ).json()["article"]
    foreign = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(b, content="foreign searchable"),
        headers=wp04.headers("article-b", tenant=1),
    ).json()["article"]
    with knowledge(tenant=1) as service:
        base_b = service.create_knowledge_base(project_b, "b")["knowledge_base_id"]
        job_b = service.ingest_document(
            project_b, base_b, version_id=UUID(foreign["version_id"])
        )
        assert job_b["status"] == "succeeded"
    with knowledge() as service:
        base_a = service.create_knowledge_base(project_a, "a")["knowledge_base_id"]
        own = service.create_knowledge_base(other_project, "own other project")[
            "knowledge_base_id"
        ]
        for article in (outside, foreign):
            job = service.ingest_document(
                project_a, base_a, version_id=UUID(article["version_id"])
            )
            assert (
                job["status"] == "failed"
                and job["error_code"] == "ERR_TENANT_FORBIDDEN"
            )
        assert (
            service.search_chunks(project_a, base_a, query="foreign searchable") == []
        )
        for project, base in ((project_b, base_b), (project_a, own)):
            with pytest.raises(ContentError) as error:
                service.search_chunks(project, base, query="foreign searchable")
            assert error.value.code == "ERR_TENANT_FORBIDDEN"
        with pytest.raises(ContentError):
            service.get_ingestion_job(project_a, base_a, job_b["job_id"])
    with wp04.db.begin() as db:
        run = db.exec_driver_sql
        assert run("""SELECT NULLIF(current_setting('geo.tenant_id',true),'') IS NULL
                      AND NULLIF(current_setting('app.current_tenant_id',true),'') IS NULL""").scalar_one()
        run("SET LOCAL ROLE role_prod_app")
        with pytest.raises(ProgrammingError), db.begin_nested():
            run(
                "INSERT INTO geo_core.knowledge_bases (tenant_id,project_id,name) VALUES (%s,%s,'blocked')",
                (wp04.tenants[0], project_a),
            )
        run("SELECT set_config('geo.tenant_id',%s,true)", (str(wp04.tenants[0]),))
        assert (
            run(
                "UPDATE geo_core.knowledge_ingestion_jobs SET status='failed' WHERE job_id=%s",
                (job_b["job_id"],),
            ).rowcount
            == 0
        )
        assert (
            run("SELECT count(*) FROM geo_core.knowledge_chunk_embeddings").scalar_one()
            == 0
        )
