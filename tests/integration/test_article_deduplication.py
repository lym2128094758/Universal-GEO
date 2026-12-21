from concurrent.futures import ThreadPoolExecutor


def test_concurrent_article_deduplication_and_replay(wp04) -> None:
    data = wp04.import_data(wp04.project())

    def submit(key: str):
        return wp04.client.post(
            "/articles/import", json=data, headers=wp04.headers(key)
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.map(submit, ("import-a", "import-b"))
    assert sorted([first.status_code, second.status_code]) == [200, 201], [
        first.text,
        second.text,
    ]
    assert (
        first.json()["article"]["source_article_id"]
        == second.json()["article"]["source_article_id"]
    )
    repeated = submit("import-a")
    assert repeated.status_code == first.status_code
    assert repeated.json() == first.json()
    with wp04.db.connect() as db:
        assert (
            db.exec_driver_sql(
                "SELECT count(*) FROM geo_core.source_articles"
            ).scalar_one()
            == 1
        )
        assert (
            db.exec_driver_sql(
                "SELECT count(*) FROM geo_core.article_versions"
            ).scalar_one()
            == 1
        )


def test_duplicate_revision_returns_existing_version(wp04) -> None:
    data = wp04.import_data(wp04.project())
    original = wp04.client.post(
        "/articles/import", json=data, headers=wp04.headers("original")
    ).json()["article"]
    changed = dict(
        data,
        article_id=original["source_article_id"],
        parent_version_id=original["version_id"],
        content="fixture update",
    )
    first = wp04.client.post(
        "/articles/import", json=changed, headers=wp04.headers("v1")
    )
    second = wp04.client.post(
        "/articles/import", json=changed, headers=wp04.headers("v1-any")
    )
    assert first.status_code == 201 and second.status_code == 200
    assert (
        first.json()["article"]["version_id"] == second.json()["article"]["version_id"]
    )
