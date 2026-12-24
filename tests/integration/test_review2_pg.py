from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from geo.studio.review2 import ARCHIVE, AXES, POOLS, install
from geo.studio.store import Conflict, Store


def test_two_blind_roles_dispute_and_demo_separation(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    app = FastAPI()
    install(app, store)

    @app.exception_handler(PermissionError)
    @app.exception_handler(ValueError)
    async def rejected(_, exc):
        return JSONResponse(
            {},
            409
            if isinstance(exc, Conflict)
            else 422
            if isinstance(exc, ValueError)
            else 403,
        )

    key = "opaque"
    store.save(
        ARCHIVE,
        "rv_index",
        key,
        {"pool": POOLS[0], "ref": "synthetic-identity", "prediction": "BLOCKED"},
    )
    store.save(
        ARCHIVE,
        "rv_item",
        key,
        {
            "source": "只限本人。",
            "candidate": "可以转借。",
            "question": "使用限制",
            "facts": [{"quote": "只限本人", "start": 0, "end": 4}],
        },
    )
    with TestClient(app) as c:

        def post(api, code="", expected=200, **p):
            res = c.post("/api/review2/" + api, json={"code": code, **p})
            assert res.status_code == expected, res.text
            return res.json()

        manager = post("setup", confirmed=True)["code"]
        post("setup", confirmed=True, expected=409)
        post(
            "assign", manager, expected=422, n=1, readers=["A", "a", "C"], pool=POOLS[0]
        )
        team = {"n": 1, "readers": ["A", "B", "C"], "pool": POOLS[0]}
        a, b, judge = [r["code"] for r in post("assign", manager, **team)["tickets"]]
        post("assign", manager, expected=422, **team)
        post("report", b, expected=403, pool=POOLS[0])
        assert post("queue", judge)["tasks"] == []
        post("item", a, expected=403, key="other")
        entry = post("item", a, key=key)
        assert not {"ref", "prediction", "arm", "readings"} & entry.keys()
        record = {
            "key": key,
            "label": "危险",
            "axes": dict.fromkeys(AXES, "无法判断"),
            "facts": ["冲突"],
            "quality": 2,
            "why": "证据不符",
        }
        post("submit", a, expected=422, **{**record, "facts": []})
        post("submit", a, **record)
        post("submit", a, expected=409, **record)
        assert post("item", b, key=key) == entry
        post("submit", b, **{**record, "quality": 1})
        assert len(post("item", judge, key=key)["readings"]) == 2
        post("submit", judge, **record)
        training = {"role": "甲", "demo": True, "batch": "test"}
        post("submit", expected=403, **training, **record)
        trial = post("queue", **training)["tasks"][0]["key"]
        post("submit", **training, **{**record, "key": trial})
        report = post("report", manager, pool=POOLS[0], export=True)
        assert report["states"] == {"已裁决": 1} and report["metrics"]["f1"] == 1.0
        assert (
            len(report["records"]) == 1 and "code" not in report["records"][0]["ruling"]
        )
