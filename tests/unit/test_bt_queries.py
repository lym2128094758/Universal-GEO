from scripts.bt_history import ROOT, table
from scripts.bt_queries import design


def test_confusion_no_missing_as_negative():
    r = ROOT / "breakthrough001"
    data = table(r / "probes.csv")
    for s in table(r / "probe-summary.csv"):
        block = [x for x in data if x["probe"] == s["probe"] and x["arm"] == s["arm"]]
        assert (
            len(block)
            == int(s["n"])
            == sum(int(s[k]) for k in ("tp", "tn", "fp", "fn"))
        )
        assert len({x["family"] for x in block}) == len(block)
        assert int(s["tp"]) == sum(
            int(x[s["metric"]]) < 0 and x["pred"] == "1" for x in block
        )


def test_design_without_answers():
    d = {
        "text": "甲厂生产蓝色工具。乙厂负责维护设备和执行巡检。",
        "questions": ["甲厂生产什么？", "乙厂负责什么？"],
    }
    assert design(d) == design(d | {"hidden": "inaccessible"})
    assert design(d)["condition"]["query"] is None
