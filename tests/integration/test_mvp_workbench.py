import base64
import json

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio.api import studio
from geo.studio.flow import resources
from geo.studio.mvp_api import conflicts, decide, layout
from geo.studio.store import Conflict, Store
from tests.unit.test_mvp_platform import example


def test_mvp_two_project_and_revision_fences(db):
    command.upgrade(Config("alembic.ini"), "head")
    st = Store(db)
    for s in ("审阅甲", "审阅乙"):
        st.save("_", "project", s, {"description": "测试"})
    s = "审阅甲"
    t = "社区夜校公布了招生安排。学员可以前往大厅登记。"
    qs = ["夜校公布了什么？", "在哪里登记？"]
    doc = {
        "text": t,
        "format": "markdown",
        "frozen": [],
        "query": qs[0],
        "queries": qs,
        "name": "夜校",
    }
    st.save(s, "article", "夜校", doc)
    stamp = resources(st, s, "")[2]
    candidate = layout(doc, qs, [])
    assert candidate and layout(doc | {"frozen": [[0, 1]]}, qs, []) is None
    assert conflicts("展厅的开放时间是九点。展厅的开放时间是十点。")
    base = {
        "name": "夜校",
        "revision": 1,
        "retained": t,
        "scope": "",
        "queries": qs,
        "stamp": stamp,
        "drafts": {
            "layout": candidate,
            "geo": {"status": "REVIEW_REQUIRED"},
            "bad": {"status": "BLOCKED"},
        },
    }
    st.save(s, "mvp_run", "r", base)
    p = {
        "space": s,
        "run": "r",
        "action": "accept",
        "revision": 1,
        "method": "layout",
        "confirm": True,
    }
    for changes in [
        {"space": "审阅乙"},
        {"method": "geo"},
        {"method": "bad", "action": "review"},
        {"confirm": False},
    ]:
        with pytest.raises(PermissionError):
            decide(st, p | changes)
    st.save(s, "mvp_run", "stale", base | {"stamp": "revoked"})
    with pytest.raises(Conflict):
        decide(st, p | {"run": "stale"})
    assert decide(st, p)["revision"] == 2
    with pytest.raises(Conflict):
        decide(st, p)
    assert decide(st, p | {"action": "restore", "revision": 2})["revision"] == 3
    assert st.read(s, "article", "夜校")[0]["body"] == doc
    with pytest.raises(PermissionError):
        decide(st, p | {"action": "restore", "revision": 3})
    st.save(s, "mvp_run", "rr", base | {"revision": 3})
    p.update(run="rr", revision=3, method="geo", action="review")
    assert decide(st, p)["action"] == "review"
    assert decide(st, p | {"action": "retain"})["revision"] == 3


def test_mvp_manual_import_and_no_cross_read(db, tmp_path, monkeypatch):
    from geo.studio import api

    monkeypatch.setattr(api, "ROOT", tmp_path)
    command.upgrade(Config("alembic.ini"), "head")
    with TestClient(studio(db, workers=0), base_url="http://127.0.0.1") as client:
        st = Store(db)
        for s in ("试验甲", "试验乙"):
            st.save("_", "project", s, {"description": "测试"})

        def post(kind, s="试验甲", **kwargs):
            return client.post(
                "/api/flow/mvp-record", json={"kind": kind, "space": s, **kwargs}
            )

        data = base64.b64encode(json.dumps([example()]).encode()).decode()
        assert post("observe", data=data, format="json").status_code == 200
        assert post("observe", data=data, format="json").status_code == 409
        assert len(post("history").json()["obs"]) == 1
        assert not post("history", "试验乙").json()["obs"]
        assert (
            len(post("schedule", platform="豆包", cycle="weekly").json()["manual"]) == 3
        )
