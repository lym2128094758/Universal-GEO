import base64
from hashlib import sha256

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio import api
from geo.studio.store import Store


def test_imported_draft_and_revision_copy(tmp_path, db, monkeypatch):
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(api, "ROOT", tmp_path)
    space = "研究草稿"
    key = {"space": space, "name": "带原件的草稿"}
    raw = "原始文件正文。\r\n第二段。".encode()
    with TestClient(api.studio(db, workers=0), base_url="http://localhost") as c:

        def post(path, p):
            return c.post("/api/" + path, json=p)

        doc = post(
            "import",
            {
                "space": space,
                "format": "markdown",
                "data": base64.b64encode(raw).decode(),
            },
        ).json()
        origin = doc["origin"]
        draft = {**key, **doc, "query": "内容", "revision": 0, "base": 0, "frozen": []}
        assert post("flow/draft", draft).status_code == 200
        reopened = c.get("/api/flow/draft", params=key | {"expected": 1}).json()[0][
            "body"
        ]
        assert reopened["origin"] == origin
        assert (
            post("flow/draft", draft | {"base": 1, "text": "草稿第二版"}).status_code
            == 200
        )
        for forged in [
            origin | {"positions": []},
            origin | {"sha256": "../raw"},
            origin | {"file": "untrusted"},
        ]:
            assert (
                post("flow/draft", draft | {"base": 2, "origin": forged}).status_code
                == 422
            )
        assert post("flow/draft", draft | {"space": "离线示例"}).status_code == 422
        article = {**key, "kind": "article", "body": {**draft, "text": "定稿"}}
        assert post("save", article).status_code == 409
        assert post("save", article | {"draft_base": 1}).status_code == 409
        article["draft_base"] = 2
        assert post("save", article).status_code == 200
        saved = Store(db).read(space, "article", key["name"])[0]["body"]
        assert saved["text"] == "定稿" and saved["origin"] == origin
        history = c.get("/api/flow/draft-history", params=key).json()
        assert [r["revision"] for r in history] == [2, 1]
        assert all("body" not in r and "text" not in r for r in history)
        assert (
            c.get("/api/flow/draft-history", params=key | {"space": "离线示例"}).json()
            == []
        )
        old = c.get("/api/flow/draft-copy", params=key | {"revision": 1}).json()
        assert (
            old["origin"] == origin
            and old["text"] == doc["text"]
            and "revision" not in old
        )
        assert (
            c.get("/api/flow/draft-copy", params=key | {"revision": 9}).status_code
            == 409
        )
        assert (
            c.get(
                "/api/flow/draft-copy",
                params=key | {"revision": 1, "space": "离线示例"},
            ).status_code
            == 409
        )
        original = (
            tmp_path / "objects" / sha256(space.encode()).hexdigest() / origin["sha256"]
        )
        original.write_bytes(b"broken")
        assert (
            c.get("/api/flow/draft-copy", params=key | {"revision": 1}).status_code
            == 422
        )
        assert post("save", article | {"base": 1}).status_code == 422
        assert len(Store(db).read(space, "article", key["name"], True)) == 1
        assert len(Store(db).read(space, "draft", key["name"], True)) == 2
