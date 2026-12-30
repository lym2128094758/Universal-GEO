from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio import service
from geo.studio.api import studio
from scripts.review001_desk import DEMO, shadow_report


def test_isolated_desk_does_not_save(db, tmp_path, monkeypatch):
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(service, "ROOT", tmp_path)
    with TestClient(studio(db, workers=0), base_url="http://127.0.0.1") as c:
        assert c.post("/api/projects", json={"name": "shadow"}).status_code == 200
        body = {**service.DEMO, "text": DEMO[0]}
        row = {"space": "shadow", "kind": "article", "name": body["name"], "body": body}
        assert c.post("/api/save", json=row).json() == 1
        path = "/api/project?space=shadow"
        before = c.get(path).json()
        assert before["articles"]
        assert "待核声明" in shadow_report(body["text"], DEMO[1])
        assert before == c.get(path).json()
        assert c.post("/api/save", json=row).status_code == 409
