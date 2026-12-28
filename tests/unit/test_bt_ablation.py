from scripts.bt_ablation import variants
from scripts.bt_history import ROOT, table


def test_matched_arms():
    z = table(ROOT / "breakthrough001/factor.csv")
    assert len(z) == 504
    idx = {(r["family"], r["arm"]): r for r in z}
    for k in {r["family"] for r in z}:
        a = idx[k, "F07"]
        assert a["repeat"] == "1"
        assert idx[k, "F04"]["repeat"] == "2"
        assert idx[k, "F08"]["qcount"] == "0"
        assert a["length"] == idx[k, "F19"]["length"] == idx[k, "F20"]["length"]
        assert a | {"arm": "F16"} == idx[k, "F16"]


def test_no_location():
    assert not variants({"text": "。", "questions": ["什么？", "谁？"]})
