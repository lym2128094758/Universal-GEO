import pytest

from geo.studio.engine_v3_guard import spans
from scripts.bt_history import ROOT, table
from scripts.bt_verifier import DISPLAY, Ledger, paragraph


def test_replay_is_not_label_stripping():
    t = "资料室负责登记。循环泵在20℃模式下流量为8升。"
    a = Ledger()
    rs = spans(t)[1:]
    with pytest.raises(ValueError):
        a.issue(t, "summary", rs)
    with pytest.raises(ValueError):
        a.issue(t, "summary", rs, authorized=True, frozen=[(0, 1)])
    with pytest.raises(ValueError):
        a.issue(t, "summary", rs, authorized=True, display="要点：永久有效")
    for label, op in DISPLAY.items():
        q = "循环泵的流量是多少？" if op == "qa" else ""
        key, v = a.issue(t, op, rs, authorized=True, display=label, query=q)
        z = a.check(key, t, v, allowed=[q])
        assert not z["save"] and not z["publish"]
        lo, hi = z["label_span"]
        assert v[lo:hi].startswith(label)
        for broken in [
            v.replace("8升", "9升"),
            v + "要点：",
            v.replace("20℃", ""),
            v.replace("循环泵", "外部主体"),
        ]:
            assert a.check(key, t, broken, allowed=[q])["state"] == "BLOCK"
        assert Ledger().check(key, t, v)["state"] == "BLOCK"
        assert a.check(key, t + "。", v)["state"] == "BLOCK"
        assert a.check(key, t, v, frozen=[(0, 1)])["state"] == "BLOCK"


def test_evidence_boundary():
    rows = table(ROOT / "breakthrough001/conflicts.csv")
    assert len(rows) == 750
    for method in ["wp", "structure", "joint", "operation", "nli", "recall"]:
        assert not any(r["label"] == "danger" and r[method] == "PROVED" for r in rows)
    assert sum(r["operation"] == "PROVED" for r in rows) == 285
    assert sum(r["joint"] == "PROVED" for r in rows) == 25
    assert (
        paragraph("甲方登记。乙方核对。", "甲方登记。\n\n乙方核对。", "split")
        == "PROVED"
    )
    assert (
        paragraph("甲方登记。\n\n乙方核对。", "甲方登记。乙方核对。", "merge")
        == "PROVED"
    )
    assert paragraph("甲方登记。", "甲方免登记。", "term_replace") == "REVIEW"
    assert paragraph("甲方登记。", "甲方免登记。", "split") == "BLOCK"
