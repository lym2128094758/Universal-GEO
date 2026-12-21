from hashlib import sha256
from uuid import uuid4


def test_article_list_details_and_version_chain(wp04) -> None:
    project = wp04.project()
    data = wp04.import_data(project)
    first = wp04.client.post(
        "/articles/import", json=data, headers=wp04.headers("first")
    )
    assert first.status_code == 201, first.json()
    original = first.json()["article"]
    assert original["version_num"] == 0 and original["parent_version_id"] is None
    assert original["source_type"] == "human_original"
    assert original["content_sha256"] == sha256(data["content"].encode()).hexdigest()

    revised_data = dict(
        data,
        article_id=original["source_article_id"],
        parent_version_id=original["version_id"],
        content="fixture revision",
    )
    second = wp04.client.post(
        "/articles/import", json=revised_data, headers=wp04.headers("revision")
    )
    assert second.status_code == 201, second.json()
    revised = second.json()["article"]
    assert revised["version_num"] == 1
    assert revised["parent_version_id"] == original["version_id"]
    assert revised["root_family_id"] == original["root_family_id"]
    assert revised["source_type"] == "human_edited"
    assert revised["updated_at"] >= original["updated_at"]
    detail = wp04.client.get(
        f"/articles/{revised['source_article_id']}", headers=wp04.headers()
    )
    assert detail.json() == revised
    listing = wp04.client.get(
        "/articles",
        params={"project_id": project["project_id"]},
        headers=wp04.headers(),
    )
    assert listing.json() == [revised]
    version = wp04.client.get(
        f"/article-versions/{original['version_id']}", headers=wp04.headers()
    ).json()
    assert version["raw_content"] == data["content"] and version["version_num"] == 0
    assert version["raw_body_uri"].endswith(f"{original['version_id']}-raw")

    stale = wp04.client.post(
        "/articles/import",
        json={**revised_data, "content": "another revision"},
        headers=wp04.headers("stale"),
    )
    assert stale.status_code == 409


def test_invalid_article_ids_and_request_content_redaction(wp04) -> None:
    assert (
        wp04.client.get("/articles/not-uuid", headers=wp04.headers()).json()["code"]
        == "ERR_SCHEMA_INVALID"
    )
    assert (
        wp04.client.get(f"/articles/{uuid4()}", headers=wp04.headers()).json()["code"]
        == "ERR_TENANT_FORBIDDEN"
    )
    result = wp04.client.post(
        "/articles/import",
        json={"content": "Sensitive fixture body"},
        headers=wp04.headers("bad"),
    )
    assert result.status_code == 422
    assert "Sensitive fixture body" not in result.text
