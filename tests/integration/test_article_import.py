from hashlib import sha256

import pytest


@pytest.mark.parametrize(
    ("kind", "body", "expected"),
    [
        ("text", "粘贴测试\n正文", "粘贴测试\n正文"),
        ("markdown", "# Fixture\n\n**text**", "# Fixture\n\n**text**"),
        ("html", "<h1>Fixture</h1><p>Body</p><script>bad()</script>", "Fixture\nBody"),
    ],
)
def test_text_markdown_and_html_import(
    wp04, kind: str, body: str, expected: str
) -> None:
    project = wp04.project()
    result = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(project, input_format=kind, content=body),
        headers=wp04.headers("import"),
    )
    assert result.status_code == 201, result.json()
    article = result.json()["article"]
    version = wp04.client.get(
        f"/article-versions/{article['version_id']}", headers=wp04.headers()
    ).json()
    assert version["raw_content"] == body
    assert version["content_markdown"] == expected
    assert version["content_sha256"] == sha256(body.encode()).hexdigest()
    assert version["input_format"] == kind


def test_raw_html_file_transport(wp04) -> None:
    project = wp04.project()
    raw = b"<html><head><title>Page</title></head><body><p>Source</p></body></html>"
    response = wp04.client.post(
        "/articles/import",
        params={"project_id": project["project_id"], "title": "fixture"},
        content=raw,
        headers=wp04.headers("file") | {"Content-Type": "text/html"},
    )
    assert response.status_code == 201, response.json()
    article = response.json()["article"]
    assert article["summary"] == "Source"
    assert article["content_sha256"] == sha256(raw).hexdigest()
