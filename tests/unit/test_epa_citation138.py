import json

from scripts.evaluate_epa_comparison138 import grade, quote_support

REFERENCE = {
    "owner": "Config甲",
    "metric": "城市燃油效率",
    "condition": "城市测试",
    "reading": 25,
    "unit": "MPG",
}
HEADER = "| 对象 | 城市燃油效率（城市测试） | 公路燃油效率（公路测试） |"
GRID = (
    HEADER
    + "\n| --- | --- | --- |\n| Config甲 | 25MPG | 34MPG |\n| Config乙 | 24MPG | 25MPG |"
)


def test_citation_must_bind_matching_subject_metric_condition_and_reading():
    assert quote_support(GRID, REFERENCE)
    assert quote_support("Config甲在城市测试下城市燃油效率为25MPG。", REFERENCE)
    assert quote_support(
        "注：Config甲城市燃油效率为25MPG，适用于城市测试，来源：美国EPA汽车趋势。",
        REFERENCE,
    )
    assert not quote_support(
        GRID.replace("Config甲 | 25MPG", "Config甲 | 24MPG"), REFERENCE
    )
    assert not quote_support(GRID.replace("城市测试", "公路测试"), REFERENCE)
    assert not quote_support("| Config甲 | 25MPG | 34MPG |", REFERENCE)


def test_valid_literal_from_competitor_does_not_count_as_supported_target():
    payload = {
        "owner": "Config甲",
        "value": 25,
        "unit": "MPG",
        "condition": "城市测试",
        "source": "C1/0",
        "quote": GRID,
    }
    response = {"finish": "stop", "text": json.dumps(payload, ensure_ascii=False)}
    score = grade(response, [("C1/0", GRID)], REFERENCE)
    assert score["correct_value_owner_unit_scope"]
    assert not score["supported_citation"]
    payload["source"] = "T/0"
    response["text"] = json.dumps(payload, ensure_ascii=False)
    assert grade(response, [("T/0", GRID)], REFERENCE)["supported_citation"]
