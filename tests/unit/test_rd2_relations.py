import pytest

from geo.build_verify.relation_shadow import alert
from geo.build_verify.semantic_edit import fresh_prose


@pytest.mark.parametrize(
    "a,b,kind",
    [
        ("先收拾场地，再架设仪器。", "先架设仪器，再收拾场地。", "ORDER_REVERSED"),
        ("缺水引起叶片萎蔫。", "叶片萎蔫引起缺水。", "CAUSE_REVERSED"),
        (
            "西区开放，东区闭馆。后者休整。",
            "东区闭馆，西区开放。后者休整。",
            "REFERENT_SWAPPED",
        ),
        ("推荐旅客错峰出行。", "承诺旅客错峰出行。", "ADVICE_TO_PROMISE"),
    ],
)
def test_shadow_only(a, b, kind):
    assert alert(a, b) == [kind]
    result = fresh_prose(a, b, b, 0, len(a))
    assert kind in result["relation_shadow"]
    assert not result["authorized_for_save"]


def test_no_inference_from_independent_permutation_or_extra_scope():
    assert not alert("仓库干燥。街道封闭。", "街道封闭。仓库干燥。")
    assert not alert("甲方建议提前验证。", "乙方保证提前验证。")
    assert not alert("低温造成结冰。", "结冰引起低温。")
    assert not alert("先停止，再停止。", "先停止，再停止。")
