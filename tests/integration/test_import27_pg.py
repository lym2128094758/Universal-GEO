"""An existing partial blob must never count as a successful import."""

import base64
from hashlib import sha256

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio import api


def test_reimport_damaged_original_is_declined_without_overwrite(
    tmp_path, db, monkeypatch
):
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(api, "ROOT", tmp_path)
    space = "研究草稿"
    raw = "合成导入资料 😀\r\n原始内容。".encode()
    data = {
        "space": space,
        "data": base64.b64encode(raw).decode(),
        "format": "markdown",
    }
    with TestClient(api.studio(db, workers=0), base_url="http://localhost") as client:
        saved = client.post("/api/import", json=data)
        assert saved.status_code == 200
        name = saved.json()["origin"]["sha256"]
        original = tmp_path / "objects" / sha256(space.encode()).hexdigest() / name
        assert original.read_bytes() == raw
        assert client.post("/api/import", json=data).json() == saved.json()
        original.write_bytes(raw[:3])
        bad = client.post("/api/import", json=data)
        assert bad.status_code == 422
        assert "摘要" in bad.json()["detail"]
        assert original.read_bytes() == raw[:3]
        other = client.post("/api/import", json={**data, "space": "离线示例"})
        assert other.status_code == 200
        assert original.read_bytes() == raw[:3]
