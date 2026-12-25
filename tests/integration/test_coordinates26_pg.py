"""Validate stored Unicode code point offsets at Studio's real HTTP boundary."""

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio.api import studio
from geo.studio.store import Store


def test_coordinates_round_trip_and_reject_wrong_types(db):
    command.upgrade(Config("alembic.ini"), "head")
    space = "研究草稿"
    store = Store(db)
    source = "甲😀\r\n预约区"
    doc = {
        "name": "合成稿",
        "text": source,
        "format": "markdown",
        "frozen": [[1, 2], [4, 7]],
    }
    fact = {
        "id": "fact",
        "source": "合成来源",
        "version": "1",
        "subject": "甲",
        "attribute": "entity",
        "recorded": "2025-01-01",
        "start": "2025-01-01",
        "end": "2099-01-01",
        "authorized": True,
        "reviewed": True,
        "grade": "A",
        "source_text": source,
        "span": [0, 1],
        "quote": "甲",
        "value": "甲",
    }
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def save(kind, body, base=0):
            return client.post(
                "/api/save",
                json={
                    "space": space,
                    "kind": kind,
                    "name": doc["name"],
                    "base": base,
                    "body": body,
                },
            )

        assert save("article", doc).status_code == 200
        assert save("knowledge", fact).status_code == 200
        saved = store.read(space, "article")[0]["body"]
        assert [saved["text"][a:b] for a, b in saved["frozen"]] == ["😀", "预约区"]
        invalid = [
            [False, 1],
            [0, True],
            [0.0, 1],
            [0, 1.5],
            ["0", 1],
            [0, 8],
            [2, 2],
            [-1, 1],
            [0],
            [0, 1, 2],
            None,
            {"a": 0, "b": 1},
        ]
        rejected = []
        for pair in invalid:
            for kind, body in (
                ("article", doc | {"frozen": [pair]}),
                ("knowledge", fact | {"span": pair}),
            ):
                response = save(kind, body, 1)
                if response.status_code != 422:
                    rejected.append((kind, pair, response.status_code))
        assert not rejected
        for kind in ("article", "knowledge"):
            assert len(store.read(space, kind, history=True)) == 1


def test_invalid_preview_and_legacy_position_are_declined(db):
    command.upgrade(Config("alembic.ini"), "head")
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:
        bad = {
            "text": "甲乙",
            "frozen": [[False, 1]],
            "name": "错误旧稿",
            "format": "markdown",
            "query": "甲",
        }
        space = "研究草稿"
        assert (
            client.post("/api/verify", json={**bad, "candidate": "甲乙"}).status_code
            == 422
        )
        Store(db).save(space, "article", bad["name"], bad)
        assert (
            client.post(
                "/api/verify",
                json={
                    **bad,
                    "space": space,
                    "candidate": "甲乙",
                    "revision": 1,
                    "frozen": [],
                },
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/flow/plan",
                json={
                    "space": space,
                    "name": bad["name"],
                    "revision": 1,
                    "queries": ["甲"],
                    "budget": 1,
                    "strategies": [],
                    "algorithm": "AUTO",
                    "mode": "多轮动态优化",
                },
            ).status_code
            == 422
        )
        assert not Store(db).read(space, "flow_plan")
