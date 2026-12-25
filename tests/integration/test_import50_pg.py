import base64
import io
from types import SimpleNamespace
from unittest.mock import Mock
from zipfile import ZIP_STORED, ZipFile

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio import api
from geo.studio.article import MAX_ARTICLE_IMPORT_BYTES


def make_docx(padding):
    output = io.BytesIO()
    with ZipFile(output, "w", ZIP_STORED) as z:
        z.writestr(
            "word/document.xml",
            '<w:document xmlns:w="urn:test"><w:body><w:p><w:r>'
            "<w:t>合成导入材料。</w:t>"
            "</w:r></w:p></w:body></w:document>",
        )
        z.writestr("synthetic_padding.bin", b"0" * padding)
    return output.getvalue()


def test_import_limit_matches_browser_and_rejects_before_decoding(
    db, tmp_path, monkeypatch
):
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(api, "ROOT", tmp_path)
    decode = Mock(wraps=base64.b64decode)
    monkeypatch.setattr(api, "base64", SimpleNamespace(b64decode=decode))
    with TestClient(api.studio(db, workers=0), base_url="http://localhost") as client:
        limit = client.get("/api/bootstrap").json()["import_max_bytes"]
        assert limit == MAX_ARTICLE_IMPORT_BYTES == 12_000_000
        source = {"space": "研究草稿", "format": "docx"}
        for value in (None, True, 1, []):
            response = client.post("/api/import", json=source | {"data": value})
            assert (
                response.status_code == 422 and "编码无效" in response.json()["detail"]
            )
        padding = limit - len(make_docx(0))
        excess = base64.b64encode(make_docx(padding + 1)).decode("ascii")
        response = client.post("/api/import", json=source | {"data": excess})
        assert response.status_code == 422 and "12 MB" in response.json()["detail"]
        decode.assert_not_called()
        assert not (tmp_path / "objects").exists()
        invalid = client.post("/api/import", json=source | {"data": "????"})
        assert invalid.status_code == 422 and "编码无效" in invalid.json()["detail"]
        decode.assert_called_once()
        valid = make_docx(padding)
        assert len(valid) == limit
        response = client.post(
            "/api/import",
            json=source | {"data": base64.b64encode(valid).decode("ascii")},
        )
        assert (
            response.status_code == 200 and response.json()["text"] == "合成导入材料。"
        )
        assert decode.call_count == 2
        (obj,) = list((tmp_path / "objects").glob("*/*"))
        assert (
            obj.read_bytes() == valid
            and obj.name == response.json()["origin"]["sha256"]
        )
