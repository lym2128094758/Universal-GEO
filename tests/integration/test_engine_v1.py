import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic import command
from alembic.config import Config

from geo.studio.engine_v1 import OBJECTIVES, approved, transact
from geo.studio.store import Conflict, Store

T = "上门维修的预约取消入口位于订单详情页，师傅出发后该入口会关闭。改期成功后，新的上门时间以确认短信为准。"
QS = ["上门维修的预约取消入口在哪里？", "改期后怎样确认新的上门时间？"]


@pytest.fixture
def unit(db):
    command.upgrade(Config("alembic.ini"), "head")
    st = Store(db)
    for tenant in ("东区", "西区"):
        st.save("_", "project", tenant, {"description": "隔离夹具"})
        st.save(
            tenant,
            "article",
            "预约",
            {
                "text": T,
                "format": "markdown",
                "frozen": [],
                "queries": QS,
                "query": QS[0],
                "name": "预约",
            },
        )
    p = {"space": "东区", "name": "预约", "revision": 1}
    plan = transact(
        st,
        p
        | {"action": "plan", "purpose": OBJECTIVES[0], "queries": QS, "external": True},
    )
    assert plan["external"] and len(plan["actions"]) == 2
    p.update(task=plan["task"], slots=[z["slot"] for z in plan["actions"]])
    ticket = transact(st, p | {"action": "ticket"})
    return st, p | {"digest": ticket["digest"]}, ticket


def test_handoff_cross_tenant_stale_and_revocation(unit):
    st, p, t = unit
    for changes in [
        {"space": "西区"},
        {"name": "另一篇"},
        {"digest": "tampered"},
        {"approved": True},
    ]:
        with pytest.raises(PermissionError):
            transact(
                st, p | {"action": "paste", "raw": json.dumps(t["example"])} | changes
            )
    with pytest.raises(Conflict):
        transact(st, p | {"action": "reopen", "revision": 2})
    transact(st, p | {"action": "revoke"})
    for k in ("reopen", "paste", "export", "ticket", "deterministic"):
        with pytest.raises(PermissionError):
            transact(st, p | {"action": k})


def test_concurrent_duplicate_and_manual_gate(unit):
    st, p, t = unit
    altered = t["example"]
    altered[0]["text"] = altered[0]["text"].replace("位于", "设在")

    def submit(_):
        try:
            return transact(st, p | {"action": "paste", "raw": json.dumps(altered)})
        except Conflict:
            return None

    with ThreadPoolExecutor(2) as exe:
        results = [x for x in exe.map(submit, [1, 2]) if x]
    assert len(results) == 1
    assert results[0]["options"][0]["status"] in ("REVIEW_REQUIRED", "BLOCKED")
    with pytest.raises(PermissionError):
        transact(st, p | {"action": "save_layout", "step": 1, "index": 0})
    with pytest.raises(PermissionError):
        approved(st, p | {"action": "approved"})
    assert st.read("东区", "article", "预约")[0]["body"]["text"] == T


def test_layout_roundtrip_and_stale_export(unit):
    st, p, _t = unit
    r = transact(st, p | {"action": "deterministic"})
    idx = next(i for i, x in enumerate(r["options"]) if x["status"] == "LAYOUT_ONLY")
    transact(st, p | {"action": "save_layout", "step": 1, "index": idx})
    assert approved(st, p | {"action": "approved"})["text"].replace("\n", "") == T
    assert (
        transact(st, p | {"action": "reopen", "revision": 2})["plan"]["state"]
        == "SAVED_LAYOUT"
    )
    approved(st, p | {"action": "restore"})
    assert st.read("东区", "article", "预约")[0]["body"]["text"] == T
    with pytest.raises(PermissionError):
        approved(st, p | {"action": "approved"})


def test_revoked_saved_copy_never_reexported(unit):
    st, p, _t = unit
    r = transact(st, p | {"action": "deterministic"})
    idx = next(i for i, x in enumerate(r["options"]) if x["status"] == "LAYOUT_ONLY")
    transact(st, p | {"action": "save_layout", "step": 1, "index": idx})
    transact(st, p | {"action": "revoke"})
    for name in ("restore", "approved"):
        with pytest.raises(PermissionError):
            approved(st, p | {"action": name})
