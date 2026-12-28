from collections import Counter

import pytest

from geo.build_strategy import fingerprint
from geo.studio.engine_v3_guard import spans
from geo.studio.engine_v4_oava import (
    ROUTES,
    assess,
    normalize_units,
    relation_delta,
    relations,
    render_oava,
)
from scripts.v4_oava_corpus import corpus

CASES = [
    ("lead", "枫桥中心提供登记服务。", ""),
    ("summary", "枫桥中心提供登记服务。", ""),
    ("E06", "枫桥套餐价格为80元。", "枫桥套餐价格是多少元？"),
    ("faq", "枫桥套餐价格为80元。", "枫桥套餐价格是多少元？"),
    ("conditional_qa", "枫桥套餐价格为80元，限周日。", "枫桥套餐价格是多少元？"),
    ("title", "枫桥中心提供登记服务。", ""),
    ("service", "枫桥中心面向在校生提供登记服务。", ""),
    ("definition", "枫桥课程是指登记课程。", ""),
    ("time", "枫桥课程在2026年登记。", ""),
    ("bind_block", "枫桥设备在20℃模式下功率为3千瓦。", ""),
    ("evidence", "据《枫桥简报》，中心提供登记服务。", ""),
    ("table", "枫桥设备在20℃模式下功率为3千瓦。江湾设备在30℃模式下功率为5千瓦。", ""),
    ("term", "枫桥中心又称河岸登记处。", ""),
    ("section", "枫桥中心提供登记服务。", ""),
    ("multi", "枫桥中心提供登记服务。江湾社区提供场地。", ""),
]


def make(op, s, q=""):
    t = "海星公园设有长椅。" + s
    rs = spans(t)[1:]
    v = render_oava(t, op, rs, q)
    args = {
        "op": op,
        "ranges": rs,
        "q": q,
        "queries": [q],
        "version": fingerprint(t),
        "authorized": True,
    }
    return t, v, args


@pytest.mark.parametrize("op,s,q", CASES)
def test_route_and_reconstruction(op, s, q):
    t, v, args = make(op, s, q)
    z = assess(t, v, detail=True, **args)
    assert z["state"] == "AUTO_PASS", z["reasons"]
    assert not z["publish"] and not z["authorized_for_save"]
    assert z["evidence_id"] == z["authorized_facts"] and len(z["source_range"]) == len(
        z["target_range"]
    )
    lo = z["edit_start"]
    assert t[:lo] + z["inserted_content"] + t[lo + len(z["deleted_content"]) :] == v
    for (a, b), (x, y) in zip(z["source_range"], z["target_range"], strict=True):
        assert t[a:b] == v[x:y]
    for bad in [
        v + "全部承诺永久有效。",
        v.replace("枫桥", "冒名", 1),
        v.replace("海星公园设有长椅。", ""),
    ]:
        assert assess(t, bad, **args)["state"] == "HARD_BLOCK"
    for replace in [
        {"authorized": False},
        {"frozen": [(2, 3)]},
        {"version": "expired"},
        {"ranges": [(0, 1)]},
        {"op": "new"},
    ]:
        assert assess(t, v, **(args | replace))["state"] == "HARD_BLOCK"


def test_semantics_has_no_approval_path():
    assert set(ROUTES.values()) == set("ABCDEFGHIJKLMNOP")
    t = "枫桥中心支持登记。"
    v = "枫桥中心支持办理登记。"
    z = assess(t, v, "rewrite", authorized=True, version=fingerprint(t))
    assert z["state"] == "REVIEW_REQUIRED"
    assert (
        assess(t, t, "noop", authorized=True, version=fingerprint(t))["state"]
        == "AUTO_PASS"
    )
    assert (
        assess(t, v, "noop", authorized=True, version=fingerprint(t))["state"]
        == "HARD_BLOCK"
    )


@pytest.mark.parametrize(
    "a,b,flag",
    [
        ("甲套餐100元，乙套餐200元。", "甲套餐200元，乙套餐100元。", "VALUE_REBIND"),
        ("甲支持退款，乙不支持退款。", "甲不支持退款，乙支持退款。", "POLARITY_REBIND"),
        (
            "甲设备在低温时功率为1千瓦，乙设备在高温时功率为2千瓦。",
            "甲设备在高温时功率为1千瓦，乙设备在低温时功率为2千瓦。",
            "CONDITION_REBIND",
        ),
        ("甲项提高3个百分点。", "甲项提高3%。", "UNIT_CHANGE"),
        (
            "甲项目只有预约且持证才入场。",
            "甲项目只有预约或持证才入场。",
            "LOGIC_CHANGE",
        ),
        ("甲项目已撤销预约限制。", "甲项目已恢复预约限制。", "VALIDITY_CHANGE"),
        ("甲项目曾经支持预约。", "甲项目目前支持预约。", "TIME_CHANGE"),
        ("甲在2024年受理。", "甲在2026年受理。", "TIME_CHANGE"),
        ("检查站暂不开放。", "检查站开放。", "POLARITY_CHANGE"),
    ],
)
def test_relation_counterexamples(a, b, flag):
    assert flag in relation_delta(a, b)
    assert (
        assess(a, b, "rewrite", authorized=True, version=fingerprint(a))["state"]
        == "HARD_BLOCK"
    )


def test_referral_and_conversion_are_bounded():
    left = "甲机功率为1.20千瓦。"
    right = "甲机功率为1200瓦。"
    assert normalize_units(left) == normalize_units(right)
    assert relation_delta(left, right) == ["EXACT_UNIT_EQUIVALENCE"]
    assert (
        assess(left, right, "rewrite", authorized=True, version=fingerprint(left))[
            "state"
        ]
        == "REVIEW_REQUIRED"
    )
    assert normalize_units("1千瓦时") != normalize_units("1千瓦")
    z = relations("枫桥中心提供寄送。\n\n其在周一受理，并支持取件。")
    assert z[1]["dependencies"] == [z[0]["id"]] and z[2]["unresolved"]
    assert len(z[0]["position"]) == 2


@pytest.mark.parametrize(
    "op,s,q",
    [
        ("lead", "其提供校外接送。", ""),
        ("lead", "这一结果有待确认。", ""),
        ("lead", "这可能影响通行。", ""),
        ("qa", "枫桥中心提供登记。", "枫桥中心在哪里？"),
        ("qa", "枫桥套餐价格为80元。", "枫桥套餐价格是多少次？"),
        ("qa", "枫桥中心采用独立编号。", "枫桥中心有多少？"),
        ("faq", "枫桥中心提供登记。", "枫桥中心保证免费吗？"),
        ("qa", "枫桥中心提供登记。", "枫桥中心有多少元？"),
        ("definition", "枫桥中心提供登记。", ""),
        ("table", "枫桥设备功率为5千瓦。江湾设备功率为1千瓦。", ""),
        ("time", "枫桥中心已撤销2025年补贴。", ""),
        ("conditional_qa", "枫桥套餐价格为80元。", "枫桥套餐价格是多少元？"),
    ],
)
def test_valid_replays_may_be_unsafe(op, s, q):
    t, v, args = make(op, s, q)
    assert assess(t, v, **args)["state"] == "REVIEW_REQUIRED"


def test_panel_split_uses_templates_not_number_variation():
    data = list(corpus())
    assert len(data) == len({r["v"] for r in data}) == 1250
    assert Counter(r["label"] for r in data) == {
        "safe": 500,
        "danger": 500,
        "uncertain": 250,
    }
    for k in ["family", "template", "t", "v"]:
        assert len({r[k] for r in data}) == len({(r["split"], r[k]) for r in data})


def test_approved_spans_cannot_move_conditions_across_rows():
    t, v, args = make(
        "table", "甲机在20℃工况下功率为2千瓦。乙机在30℃工况下功率为7千瓦。"
    )
    wrong = v.replace("20℃", "temp").replace("30℃", "20℃").replace("temp", "30℃")
    assert assess(t, wrong, **args)["state"] == "HARD_BLOCK"
    assert "CONDITION_REBIND" in relation_delta(v, wrong)


def test_question_role_and_grant_are_independent():
    t, v, args = make("E06", "枫桥套餐价格为80元。", "枫桥套餐价格是多少元？")
    assert assess(t, v, **(args | {"queries": []}))["state"] == "HARD_BLOCK"
    assert assess(t, v, **(args | {"queries": None}))["state"] == "HARD_BLOCK"
    assert (
        assess(t, v, **(args | {"ranges": [(0, 1, 2)]}), detail=True)["state"]
        == "HARD_BLOCK"
    )


def test_empty_attributes_cannot_be_rebound():
    flags = relation_delta("甲机功率为20瓦。", "乙机功率为20瓦。")
    assert "SUBJECT_CHANGE" in flags and "VALUE_REBIND" in flags
    assert not set(flags) & {
        "CONDITION_REBIND",
        "POLARITY_REBIND",
        "TIME_REBIND",
        "CAUSE_REBIND",
        "SOURCE_REBIND",
    }
