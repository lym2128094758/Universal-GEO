from uuid import UUID


def test_versions_repeat_without_duplicates_and_preserve_original_history(
    wp04, knowledge
) -> None:
    original_project = wp04.project()
    project = UUID(original_project["project_id"])
    original = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(original_project),
        headers=wp04.headers("a"),
    ).json()["article"]
    edited = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(
            original_project,
            article_id=original["source_article_id"],
            content="Second fixture",
        ),
        headers=wp04.headers("b"),
    ).json()["article"]
    with knowledge() as service:
        base = service.create_knowledge_base(project, "history")["knowledge_base_id"]
        first = service.ingest_document(
            project, base, version_id=UUID(original["version_id"])
        )
        repeat = service.ingest_document(
            project, base, version_id=UUID(original["version_id"])
        )
        second = service.ingest_document(
            project, base, version_id=UUID(edited["version_id"])
        )
        assert first["status"] == second["status"] == "succeeded", (first, second)
        assert first["knowledge_version_id"] == repeat["knowledge_version_id"]
        docs = service.list_documents(project, base)
        assert len(docs) == 1
        doc = service.get_document(project, base, docs[0]["document_id"])
        assert [row["version_num"] for row in doc["versions"]] == [1, 2]
        assert doc["versions"][1]["parent_version_id"] == UUID(original["version_id"])
        assert len(service.list_chunks(project, base, doc["document_id"])) == 2
