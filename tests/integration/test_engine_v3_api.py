from concurrent.futures import ThreadPoolExecutor

import pytest

from geo.studio.engine_v1 import transact
from geo.studio.engine_v3_api import handle
from geo.studio.store import Store
from tests.integration import test_engine_v1

unit = test_engine_v1.unit


def action(unit):
    st, p, _ = unit
    spec = {k: p[k] for k in ("revision", "name", "space", "task")}
    return lambda op, **extra: handle(st, spec | {"action": op} | extra)


def test_history_version_and_revocation(unit):
    st, p, _t = unit
    call = action(unit)
    with pytest.raises(PermissionError):
        call("run", mode="auto", ids=[], width=1)
    assert len(call("diagnose")["cards"]) == 18
    with pytest.raises(ValueError):
        call("run", approved=True)
    with pytest.raises(PermissionError):
        call("history", space="西区")
    with ThreadPoolExecutor(2) as pool:
        ids = list(
            pool.map(
                lambda _: call("run", mode="manual", ids=[1], width=1)["revision"],
                [1, 2],
            )
        )
    assert sorted(ids) == [1, 2]
    assert (
        call("export", run=2)["original"]
        == st.read("东区", "article", "预约")[0]["body"]["text"]
    )
    assert len(call("history")) == 2
    transact(st, p | {"action": "revoke"})
    for a in ("history", "export", "read", "diagnose", "compile", "run"):
        with pytest.raises(PermissionError):
            call(a, run=1)


def test_lab_rollback(unit, monkeypatch):
    call = action(unit)
    call("diagnose")
    orig = Store.save

    def broken(*args, **kwargs):
        orig(*args, **kwargs)
        raise RuntimeError("rollback")

    monkeypatch.setattr(Store, "save", broken)
    with pytest.raises(RuntimeError):
        call("run", mode="manual", ids=[1], width=1)
    assert not call("history")
