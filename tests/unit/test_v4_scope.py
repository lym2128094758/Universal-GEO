import pytest

from geo.studio.engine_v4_scope import VERSION, preview


@pytest.mark.parametrize(
    "qualifier",
    [
        "不是",
        "曾为",
        "原为",
        "過去為",
        "并非",
        "不超过",
        "至少",
        "最高为",
        "约为",
        "不低于",
        "原价为",
    ],
)
def test_quantity_is_not_a_current_exact_value(qualifier):
    body = f"鹭岛套票价格{qualifier}45元。西岸套票价格为99元。"
    out = preview(body, ["鹭岛套票价格是多少元？", "西岸套票价格是多少元？"])
    assert out["selector_version"] == VERSION
    affected = [x for x in out["candidates"] if x["targets"] and x["ranges"][0][0] == 0]
    assert affected and all(
        not x["eligible"] and x["proof"]["state"] != "AUTO_PASS" for x in affected
    )
    assert all(x["id"] != out["selected_id"] for x in affected)


def test_explicit_price_and_scope():
    body = "鹭岛套票价格为450元。西岸套票价格为990元。"
    qs = ["鹭岛套票价格是多少元？", "西岸套票价格是多少元？"]
    assert preview(body, qs)["selected_id"] == "E06"
    assert preview(body, qs, frozen=[(0, 4)])["selected_id"] == "noop"
