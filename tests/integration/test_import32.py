"""Bad local files should be rejected before publishing an object."""

import base64
import io
import subprocess
from zipfile import ZipFile

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio import api, article


def archive(xml=None):
    data = io.BytesIO()
    with ZipFile(data, "w") as z:
        if xml is not None:
            z.writestr("word/document.xml", xml)
    return data.getvalue()


def test_import_reports_specific_failures_and_leaves_no_object(
    tmp_path, db, monkeypatch
):
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(api, "ROOT", tmp_path)
    cases = [
        ("docx", b"not a zip", "DOCX"),
        ("docx", archive(), "DOCX"),
        ("docx", archive("<d><body>"), "DOCX"),
        ("docx", archive("<d/>"), "DOCX"),
        ("docx", archive("<d><body/></d>"), "正文"),
        ("text", b"\xff\xfe", "UTF-8"),
        ("text", b"ab\x00c", "空字符"),
        ("unknown", b"not supported", "格式"),
        ("pdf", b"invalid", "PDF"),
    ]
    with TestClient(
        api.studio(db, workers=0),
        base_url="http://localhost",
        raise_server_exceptions=False,
    ) as c:
        errors = []

        def check(fmt, data, label):
            res = c.post(
                "/api/import",
                json={
                    "space": "研究草稿",
                    "format": fmt,
                    "data": base64.b64encode(data).decode(),
                },
            )
            if res.status_code != 422 or label not in res.text or "PRIVATE" in res.text:
                errors.append((fmt, label, res.status_code))

        for args in cases:
            check(*args)
        for exc, label in [
            (FileNotFoundError("PRIVATE"), "提取工具"),
            (subprocess.TimeoutExpired("PRIVATE", 20), "超时"),
            (subprocess.CalledProcessError(1, "PRIVATE"), "PDF"),
        ]:

            def fail(*args, error=exc, **kwargs):
                raise error

            with monkeypatch.context() as patch:
                patch.setattr(article.subprocess, "run", fail)
                check("pdf", b"%PDF-test", label)
        assert not errors
        assert not (tmp_path / "objects").exists()
        valid = c.post(
            "/api/import",
            json={
                "space": "研究草稿",
                "format": "text",
                "data": base64.b64encode("导入正常".encode()).decode(),
            },
        )
        assert valid.status_code == 200 and valid.json()["text"] == "导入正常"
