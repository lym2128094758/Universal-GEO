from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio import service
from geo.studio.api import studio
from geo.studio.service import DEMO


def test_loopback_content_review_and_tasks(db, tmp_path, monkeypatch):
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(service, "ROOT", tmp_path)
    with TestClient(studio(db, workers=0), base_url="http://127.0.0.1") as c:

        def post(name, p):
            r = c.post("/api/" + name, json=p)
            assert r.status_code == 200, r.text
            return r.json()

        assert c.get("/api/system").json()["external"] is False
        assert c.get("/", headers={"host": "attacker.invalid"}).status_code == 400
        assert (
            c.post(
                "/api/projects",
                json={"name": "x"},
                headers={"origin": "https://invalid.example"},
            ).status_code
            == 403
        )
        boot = c.get("/api/bootstrap").json()
        assert len(boot["catalog"]["operations"]) == 62
        post("validate", boot["experiment"])
        post("projects", {"name": "lab"})
        assert c.get("/api/project?space=lab").json()["articles"] == []
        row = {"space": "lab", "kind": "article", "name": DEMO["name"], "body": DEMO}
        assert post("save", row) == 1
        assert c.post("/api/save", json=row).status_code == 409
        assert len(post("diagnose", DEMO)["features"]) == 20
        data = {**DEMO, "space": "lab", "revision": 1, "algorithm": "ROLLING_H2"}
        assert "OP_01A" in post("plan", data)["result"]["operations"]
        draft = post("preview", data)
        assert (
            draft["changed"] and not post("preview", {**data, "mode": "B"})["changed"]
        )
        check = {**DEMO, "revision": 1, "space": "lab", "candidate": draft["text"]}
        assert not post("verify", check)["publication_eligible"]
        assert (
            c.post("/api/verify", json={**check, "text": "tampered"}).status_code == 409
        )
        task = post(
            "jobs",
            {"space": "lab", "kind": "experiment", "payload": boot["experiment"]},
        )
        post("jobs/" + task + "/pause", {"space": "lab"})
        assert (
            c.get("/api/jobs/" + task, params={"space": "离线示例"}).status_code == 404
        )
        assert (
            c.post(
                "/api/lifecycle", json={"space": "lab", "event": {"type": "transition"}}
            ).status_code
            == 403
        )
        assert post("backup", {"space": "lab"})["restore"] == "TEMP_TABLE_MATCH"

        assert (
            post("operation", {**data, "operation": "OP_02A"})["status"] == "DIAGNOSED"
        )
        assert post("operation", {**data, "operation": "OP_01A"})["changed"]
        post(
            "lifecycle",
            {
                "space": "lab",
                "id": "STR_CORE_0001",
                "event": {"type": "pause", "reason": "local risk test"},
                "base": 0,
            },
        )
        assert c.post("/api/preview", json=data).status_code == 403
        assert (
            c.post("/api/operation", json={**data, "operation": "OP_01A"}).status_code
            == 403
        )
