import pytest

from geo.studio.engine_v3_guard import spans
from geo.studio.fix001_qa import bound_slots, relation, variants


@pytest.mark.parametrize(
    "tail",
    [
        "。剩余部分另付。",
        "。本价格尚未生效。",
        "。该款项是保证金。",
        "。仅适用于指定用户。",
        "。另有地区限制。",
        "。收取押金。",
        "。费用按年结算。",
        "。试行期间有效。",
        "。后续取消。",
        "。北海卡价格为88元。",
        "。会员可享受。",
        "。还需支付服务费。",
        "。须加收管理费。",
        "。前提是完成登记。",
    ],
)
def test_new_document_qualifiers(tail):
    t = "北海卡价格为105元" + tail
    assert not bound_slots(t, ["北海卡价格是多少元？"])


@pytest.mark.parametrize(
    "q",
    [
        "南海卡价格是多少元？",
        "北海卡押金是多少元？",
        "北海卡价格是多少万元？",
        "北海卡价格是105元吗？",
        "北海卡一定免费吗？",
        "它的价格是多少元？",
        "北海卡价格为何上涨？",
    ],
)
def test_false_questions(q):
    t = "北海卡价格为105元。"
    assert relation(t, 0, len(t), q)["status"] != "SUPPORTED"
    assert set(variants(t, [q], [(0, len(t), q)])) == {"J"}


def test_match_before_slot_selection():
    t = "青云套餐价格是30元。红枫套餐价格为350元。"
    qs = ["青云套餐价格是多少元？", "红枫套餐价格是多少元？"]
    z = bound_slots(t, qs)
    assert [r[:2] for r in z] == spans(t)
    assert variants(t, qs, z)["G"]["answer"].endswith("青云套餐价格是30元。\n\n")


def test_date_and_mode_scopes():
    for t, q in [
        ("青云书院于1987年成立。", "青云书院何时成立？"),
        ("新绿设备在常温模式下功率为120瓦。", "新绿设备在常温模式下功率是多少瓦？"),
    ]:
        assert relation(t, 0, len(t), q)["status"] == "SUPPORTED"
    assert not bound_slots(t, ["新绿设备功率是多少瓦？"])
