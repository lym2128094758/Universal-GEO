import pytest
from alembic import command
from alembic.config import Config

from geo.studio.store import Conflict, Store


def test_queue_real_pg(db):
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")
    s = Store(db)
    assert s.save("a", "doc", "x", {}) == 1
    assert not s.read("b", "doc")
    with pytest.raises(Conflict):
        s.save("a", "doc", "x", {})
    assert s.save("a", "doc", "x", {"v": 1}, 1) == 2
    assert len(s.read("a", "doc", "x", True)) == 2
    a = s.enqueue("a", "exp", {}, "a")
    assert a == s.enqueue("a", "exp", {}, "a")
    with pytest.raises(Conflict):
        s.enqueue("a", "exp", {"x": 2}, "a")
    b = s.enqueue("b", "train", {}, "a", 5)
    stale = s.claim(-1)
    live = s.claim()
    assert live["id"] == stale["id"] == b
    with pytest.raises(Conflict):
        s.pulse(stale)
    s.pulse(live, {"n": 1})
    with pytest.raises(Conflict):
        s.control("a", b, "pause")
    s.control("b", b, "pause")
    s.control("b", b, "resume")
    assert s.claim()["checkpoint"] == {"n": 1}
    s.control("b", b, "cancel")
    s.run_one(lambda j, p: 1 / 0)
    s.control("a", a, "retry")
    s.run_one(lambda j, p: 42)
    assert s.claim() is None
    assert (
        s.rows("SELECT status FROM geo_studio.events WHERE job=:id ORDER BY seq", id=a)[
            -1
        ]["status"]
        == "done"
    )
    command.downgrade(cfg, "-1")
    assert s.rows("SELECT to_regnamespace('geo_studio') AS studio")[0]["studio"] is None
    command.upgrade(cfg, "head")
