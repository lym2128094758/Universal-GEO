"""First versions and unsaved drafts share one optimistic concurrency boundary."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio.api import studio
from geo.studio.store import Store


def test_initial_article_checks_unsaved_draft_baseline(db):
    command.upgrade(Config("alembic.ini"), "head")
    space = "研究草稿"
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:
        body = {
            "name": "并发测试",
            "format": "text",
            "text": "旧稿",
            "frozen": [],
            "query": "预约",
        }
        draft = {**body, "space": space, "revision": 0, "base": 0}
        assert client.post("/api/flow/draft", json=draft).json() == 1
        assert (
            client.post(
                "/api/flow/draft", json=draft | {"text": "当前稿", "base": 1}
            ).json()
            == 2
        )

        def commit(**extra):
            return client.post(
                "/api/save",
                json={
                    "space": space,
                    "kind": "article",
                    "name": body["name"],
                    "body": body,
                    **extra,
                },
            )

        for bad in (None, True, False, -1, 1.0, "2"):
            assert commit(draft_base=bad).status_code == 422
        for base in (None, False, 0.0, "0", -1):
            assert commit(base=base).status_code == 422
        for value in (0, 1, 3):
            assert commit(draft_base=value).status_code == 409
        assert commit().status_code == 409
        assert not Store(db).read(space, "article", body["name"])
        assert commit(draft_base=2).json() == 1
        assert commit(draft_base=2).status_code == 409
        assert (
            client.post("/api/flow/draft", json=draft | {"base": 2}).status_code == 409
        )
        assert len(Store(db).read(space, "draft", body["name"], history=True)) == 2


def test_only_one_of_concurrent_first_save_or_draft_advance_wins(db):
    command.upgrade(Config("alembic.ini"), "head")
    space = "研究草稿"
    store = Store(db)
    with (
        TestClient(studio(db, workers=0), base_url="http://localhost") as client,
        ThreadPoolExecutor(2) as pool,
    ):
        for n in range(12):
            name = f"同时提交{n}"
            initial = {
                "format": "text",
                "text": "旧稿",
                "frozen": [],
                "query": "预约",
                "revision": 0,
            }
            store.save(space, "draft", name, initial)
            gate = Barrier(2, timeout=10)

            def send(url, data, gate=gate, name=name):
                gate.wait()
                return client.post(
                    "/api/" + url, json={**data, "space": space, "name": name}
                ).status_code

            a = pool.submit(
                send, "flow/draft", initial | {"base": 1, "text": "第二窗口"}
            )
            b = pool.submit(
                send,
                "save",
                {
                    "kind": "article",
                    "base": 0,
                    "draft_base": 1,
                    "body": initial | {"name": name},
                },
            )
            statuses = a.result(), b.result()
            assert sorted(statuses) == [200, 409]
            article = store.read(space, "article", name)
            draft = store.read(space, "draft", name)[0]
            assert bool(article) == (statuses[1] == 200)
            assert draft["revision"] == (1 if article else 2)
            assert draft["body"]["text"] == ("旧稿" if article else "第二窗口")
