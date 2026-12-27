import pytest

from geo.studio.rd4_interventions import arms, preserve
from scripts.rd4_compete463 import measure
from scripts.rd4_matrix421 import family_stats, grade, metrics


def test_matched_measures():
    row = {
        "fact": "只有甲组可以申请。",
        "context": "只有甲组可以申请。乙组除外。",
        "second_fact": "乙组除外。",
        "answers": [],
    }
    assert not grade([("T", "甲组可以申请。")], row)["hit"]
    assert not measure({"C0": row["context"]}, ["C0"], 256, row)["hit"]
    assert grade([("T", row["fact"])], row)["joint"] == 0
    assert grade([("T", row["context"])], row)["joint"] == 1
    with pytest.raises(ValueError):
        metrics([])
    base = [{"hit": v, "context": 0} for v in (0, 1)]
    r = family_stats(base, base[::-1], [{"origin": "BODY_TEMPLATE"}] * 2)
    assert r["target"] == 1 and r["net"] == 0 and r["negative"] == 1


def test_control_isolation():
    t = "远山实验组在三月进行统一测试。远山实验组负责解释结果。"
    _, rows = arms(t, ["远山实验组何时进行测试？"])
    assert len(rows) == 19 and rows["E06"]["text"] != t
    assert not rows["E06"]["safe"]
    assert not any(x["authorized_for_save"] for x in rows.values())
    assert len(rows["E06"]["text"]) == len(rows["E13"]["text"])
    assert not preserve(t, t.split("。")[0] + "。")
