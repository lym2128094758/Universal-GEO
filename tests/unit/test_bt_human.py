from scripts.bt_history import ROOT
from scripts.rd2_audit225 import read


def test_review_coverage_without_votes():
    r = read(ROOT / "breakthrough001/review-proof.json")
    assert r["sizes"] == [5, 10, 20, 109] and r["groups"] == 109
    assert all(r[k] for k in ("resume", "independent", "blank", "export_import"))
    assert r["ratings"] == r["overflow"] == 0
    assert r["requests"] == r["errors"] == []
    assert r["mobile_width"] == 375
