import json
import os
from hashlib import sha256
from pathlib import Path


def test_p0_bytes_ancestry_and_local_snapshot(wp04) -> None:
    project = wp04.project()
    raw = "<p>冠军</p>"
    first = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(project, input_format="html", content=raw),
        headers=wp04.headers("raw"),
    ).json()["article"]
    second = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(
            project, article_id=first["source_article_id"], content="revision"
        ),
        headers=wp04.headers("next"),
    ).json()["article"]
    response = wp04.client.get(
        f"/article-versions/{second['version_id']}/integrity", headers=wp04.headers()
    )
    assert response.status_code == 200, response.json()
    integrity = response.json()
    assert integrity["chain"] == [first["version_id"], second["version_id"]]
    assert integrity["root_version_id"] == first["version_id"]
    assert integrity["retention"]["version_num"] == 2
    first_response = wp04.client.get(
        f"/article-versions/{first['version_id']}/integrity", headers=wp04.headers()
    ).json()
    retained = first_response["retention"]
    assert retained["version_num"] == 1
    assert retained["raw_content_length"] == len(raw.encode())
    assert retained["content_sha256"] == sha256(raw.encode()).hexdigest()
    assert retained["content_type"] == "text/html"

    snapshot = {
        "raw_html": raw,
        "source_uri": "fixture:local",
        "captured_at": "2026-01-01T00:00:00Z",
    }
    path = f"/article-versions/{first['version_id']}/snapshots"
    saved = wp04.client.post(path, json=snapshot, headers=wp04.headers("snapshot-a"))
    assert saved.status_code == 201, saved.json()
    replay = wp04.client.post(path, json=snapshot, headers=wp04.headers("snapshot-b"))
    assert replay.json() == saved.json()
    local = Path(os.environ["GEO_OBJECT_ROOT"]) / saved.json()[
        "raw_object_uri"
    ].removeprefix("geo-local://")
    payload = (local / "payload").read_bytes()
    data = json.loads(payload)
    assert (
        data["raw_html"] == raw
        and data["dom_snapshot"] is None
        and data["ax_snapshot"] is None
    )
    assert data["source_uri"] == "fixture:local"
    assert sha256(payload).hexdigest() == saved.json()["content_sha256"]
    assert saved.json()["snapshot_sha256"] == saved.json()["content_sha256"]
