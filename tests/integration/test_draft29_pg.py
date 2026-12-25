"""Draft-only intent, format and freeze changes survive without editing the body."""

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio.api import studio
from geo.studio.service import DEMO
from geo.studio.store import Store


def test_draft_preserves_queries_and_typed_positions(db):
    command.upgrade(Config("alembic.ini"), "head")
    with TestClient(studio(db, workers=0), base_url="http://localhost") as c:
        source = {"space": "离线示例", "name": DEMO["name"]}
        inp = {
            **source,
            "revision": 1,
            "base": 0,
            "text": DEMO["text"],
            "format": "text",
            "frozen": [[0, 2]],
            "query": "使用条件",
            "queries": ["使用条件", "如何预约"],
        }

        def save(**patch):
            return c.post("/api/flow/draft", json=inp | patch)

        def current():
            return c.get("/api/flow/draft", params=source).json()[0]

        assert save().status_code == 200
        original = current()
        assert original["body"] == {
            k: inp[k]
            for k in ("revision", "text", "format", "frozen", "query", "queries")
        }
        assert save().status_code == 409
        for bad in [
            {"frozen": [[0, True]]},
            {"format": "unknown"},
            {"queries": "预约"},
            {"queries": [False]},
            {"revision": True},
            {"base": True},
        ]:
            assert save(**({"base": 1} | bad)).status_code == 422
        assert save(base=1, revision=0).status_code == 409
        assert current() == original
        assert not c.get(
            "/api/flow/draft", params={**source, "space": "研究草稿"}
        ).json()
        old = {k: v for k, v in inp.items() if k != "queries"}
        assert c.post("/api/flow/draft", json=old | {"base": 1}).status_code == 200
        assert current()["body"]["query"] == "使用条件"
        assert (
            Store(db).read(source["space"], "article", source["name"])[0]["revision"]
            == 1
        )


def test_first_draft_directory_scoped_and_version_checked(db):
    command.upgrade(Config("alembic.ini"), "head")
    with TestClient(studio(db, workers=0), base_url="http://localhost") as c:
        owner = "研究草稿"
        fields = {"space": owner, "name": "待定稿"}
        draft = {
            **DEMO,
            **fields,
            "queries": ["查询一", "查询二"],
            "query": "查询一",
            "base": 0,
            "revision": 0,
        }

        def directory(space):
            return c.get("/api/project", params={"space": space}).json()["new_drafts"]

        assert c.post("/api/flow/draft", json=draft).json() == 1
        assert (
            c.post(
                "/api/flow/draft", json=draft | {"base": 1, "text": "二次编辑😀"}
            ).json()
            == 2
        )
        assert directory("离线示例") == []
        (row,) = directory(owner)
        assert (
            row["name"] == "待定稿" and row["revision"] == 2 and row["characters"] == 5
        )
        assert set(row) == {"name", "revision", "characters", "created", "format"}

        def reopen(rev):
            return c.get("/api/flow/draft", params=fields | {"expected": rev})

        assert reopen(1).status_code == 409
        (saved,) = reopen(2).json()
        assert (
            saved["body"]["queries"] == draft["queries"]
            and saved["body"]["text"] == "二次编辑😀"
        )
        assert (
            c.post(
                "/api/save",
                json={
                    **fields,
                    "kind": "article",
                    "body": {**saved["body"], "name": "待定稿"},
                },
            ).status_code
            == 200
        )
        assert not directory(owner)
        assert reopen(2).status_code == 409
        assert len(Store(db).read(owner, "draft", fields["name"], history=True)) == 2
