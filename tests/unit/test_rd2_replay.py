import pytest

from scripts.rd2_replay279 import POLICIES, coverage, forecast


def test_union_requires_exact_unique_source_offsets():
    chunks = {"a": "上游甲", "b": "乙", "c": "丙下游"}
    assert coverage(chunks, {"c": "丙", "a": "上游甲"}, "甲乙丙") == 0
    assert coverage(chunks, {"c": "丙", "b": "乙", "a": "上游甲"}, "甲 乙丙") == 1
    assert coverage(chunks, {}, "不存在") is None
    assert coverage({"a": "甲甲甲"}, {"a": "甲甲"}, "甲甲") is None
    with pytest.raises(ValueError):
        coverage(chunks, {"a": "游甲"}, "甲")


def test_missing_prediction_does_not_compete():
    result = forecast("原稿", "示例", {"O": 2, "S": None, "H": 2})
    assert set(result) == set(POLICIES)
    assert all(r["operations"] == [] for r in result.values())
