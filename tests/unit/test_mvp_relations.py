from datetime import UTC, datetime, timedelta

from geo.build_strategy import fingerprint
from geo.build_verify.mvp_relations import Grant, compare
from scripts.rd4_safety453 import challenge


def check(s, c, **kw):
    return compare(s, c, version=fingerprint(s), **kw)["status"]


def test_rebind_and_unknown():
    v = challenge(0)
    assert check(v["original"], v["equivalent"]) == "PASS"
    for k in ("entity", "number", "relation", "scope"):
        assert check(v["original"], v[k]) == "BLOCKED"
    assert check("甲项目仅在批准后开放。", "甲项目开放。") == "REVIEW_REQUIRED"
    s = "样机甲的实测续航为三小时。"
    assert check(s, s.replace("三", "十")) == "BLOCKED"
    assert check(s, s.replace("的", ""), frozen=[(0, 2)]) == "BLOCKED"


def test_directional_contracts():
    a = "设备甲的额定功率为三千瓦。"
    b = "样机乙支持预约。"
    s = a + "\n\n" + b
    assert check(s, b + "\n\n" + a, contract="structure") == "PASS"
    assert check(s, a) == "BLOCKED"
    assert check(s, a, contract="summary", required=[0]) == "PASS"
    assert check(s, b, contract="summary", required=[0]) == "BLOCKED"
    assert (
        check(s, a, contract="qa", required=[0], query="设备甲的额定功率是多少？")
        == "PASS"
    )
    assert (
        check(s, a, contract="qa", required=[0], query="设备乙的额定功率是多少？")
        == "REVIEW_REQUIRED"
    )
    assert (
        check(s + a, a, contract="qa", required=[0], query="设备甲的额定功率是多少？")
        == "REVIEW_REQUIRED"
    )


def test_expiring_grant_scope():
    dt = datetime.now(UTC)
    g = Grant(
        "F",
        "样机甲支持联网。",
        "实验记录",
        fingerprint("样机甲支持联网。"),
        dt,
        dt + timedelta(hours=1),
        True,
    )
    kw = {"contract": "supplement", "grant": g, "fact_id": "F"}
    a = "说明。"
    b = a + "\n\n" + g.statement + "〔实验记录〕"
    assert check(a, b, **kw, at=dt) == "PASS"
    assert check(a, b, **kw, at=g.end) == "BLOCKED"
    assert check(a, b + "无条件。", **kw, at=dt) == "BLOCKED"
