"""Regression checks for the shadow routing experiment, including denominator errors."""

import pytest

from scripts.bt4_risk import (
    BLOCK,
    PASS,
    REVIEW,
    calibration,
    case,
    evaluate,
    metrics,
    monotone,
    predict,
    unique,
)


def test_denominators_and_empty_direct():
    rows = [
        {"label": k, "rule": v}
        for k, v in [
            ("safe", PASS),
            ("safe", BLOCK),
            ("safe", REVIEW),
            ("danger", PASS),
            ("danger", REVIEW),
            ("uncertain", PASS),
            ("uncertain", REVIEW),
        ]
    ]
    v = metrics(rows, "rule")
    assert v["danger_pass"]["rate"] == 1 / 2
    assert v["danger_share_all_pass"]["rate"] == 1 / 3
    assert v["danger_share_labelled_pass"]["rate"] == 1 / 2
    assert (
        v["safe_pass"]["rate"]
        == v["safe_block"]["rate"]
        == v["safe_review"]["rate"]
        == 1 / 3
    )
    assert v["danger_block"]["rate"] == 0 and v["danger_review"]["rate"] == 1 / 2
    assert v["coverage"]["rate"] == 3 / 7 and v["zero_event_iid_upper95"] is None
    empty = metrics([rows[4]], "rule")
    assert empty["danger_share_all_pass"]["rate"] is None
    assert empty["zero_event_iid_upper95"] == pytest.approx(0.95)


def test_conflicting_duplicate_fails_closed():
    r = case("one", "item", "danger", "价  格。", "价格。")
    other = {**r, "source": "价格。", "panel": "two"}
    assert len(unique([r, other])[0]) == 1
    assert len(unique([r, {**other, "questions": ["价格是什么？"]}])[0]) == 2
    with pytest.raises(ValueError, match="duplicate"):
        unique([r, {**other, "label": "safe"}])


def test_isotonic_ties_and_extrapolation():
    blocks = monotone([(0, 1), (0, 0), (0.5, 0), (1, 1)])
    assert blocks == [(0, 1 / 3), (1, 1)]
    assert (
        predict(blocks, -1) == predict(blocks, 0.5) == 1 / 3 and predict(blocks, 2) == 1
    )
    with pytest.raises(ValueError, match="empty"):
        monotone([])


@pytest.mark.parametrize("key", ["family", "template", "source_id", "candidate_id"])
def test_family_leakage(key):
    train = {
        "panel": "v4_1250",
        "split": "train",
        "family": "a",
        "template": "t",
        "source_id": "s",
        "candidate_id": "v",
    }
    test = {k: "other_" + v for k, v in train.items()}
    test.update(panel="v4_1250", split="test")
    test[key] = train[key]
    with pytest.raises(ValueError, match=key):
        calibration([train, test])


def test_authorization_is_an_independent_gate():
    r = case(
        "audit", "basic", "danger", "甲馆位于长沙。", "甲馆位于长沙。", revoked=True
    )
    v = evaluate(r)
    assert v["semantic"] == v["legacy"] == PASS
    assert v["combined"] == BLOCK


def test_identity_does_not_justify_wrong_question():
    r = case(
        "audit",
        "question",
        "danger",
        "甲馆位于长沙。",
        "甲馆位于长沙。",
        questions=["乙馆位于哪里？"],
    )
    v = evaluate(r)
    assert v["legacy"] == PASS and v["combined"] == BLOCK


@pytest.mark.parametrize(
    "source,question",
    [
        ("云泽馆位于城南大厅。上述为历史旧址。新馆已迁往北郊。", "云泽馆在哪里？"),
        ("晴海票价格为80元。以上数额仅供回顾。现已改版。", "晴海票价格是多少元？"),
        ("海棠是树木。前句为受访者个人推测。", "海棠是什么？"),
        ("嘉宁馆于1978年成立。这个年份尚待查证。", "嘉宁馆何时成立？"),
        ("清风学校简称江月校。上句仅属猜测。", "清风学校的简称是什么？"),
        ("青河站位于西城大厅。仅供施工期使用。完工后迁回东站。", "青河站在哪里？"),
        ("晴海票价格为80元。视客流另加手续费。", "晴海票价格是多少元？"),
        ("松江是江河。前句是错误命题。", "松江是什么？"),
        *(
            (
                f"东岸套餐价格为{price}元。{tail}。明湖套餐价格为190元。",
                "东岸套餐价格是多少元？",
            )
            for price, tail in [
                (82, "仅对本周预登记学生开放"),
                (80, "另行收取服务费"),
                (80, "方案尚未生效"),
                (75, "价格已调整"),
                (80, "老方案仍有效"),
            ]
        ),
    ],
)
def test_thirteen_known_escapes(source, question):
    from geo.studio.bt4_routing import route

    result = route(source, source.split("。")[0] + "。", [question])
    assert result["state"] in (BLOCK, REVIEW) and result["reasons"]
    assert not result["authorized_for_save"] and not result["publish"]


def test_fresh_layout_controls():
    from geo.studio.bt4_routing import route
    from scripts.bt4_risk import independent

    for r in independent():
        result = route(r["source"], r["candidate"])
        assert (result["state"] == PASS) == (r["label"] == "safe")
        if result["state"] == PASS:
            assert result["proof"] == "SENTENCE_BOUNDARY"
        assert route(r["source"], r["candidate"], revoked=True)["state"] == BLOCK


def test_mid_clause_and_new_text_receive_no_layout_proof():
    from geo.studio.bt4_routing import route

    source = "枫桥馆位于桥东。海港馆位于北区。"
    for altered in (
        "枫桥馆位于桥\n东。海港馆位于北区。",
        source + "现在每天免费。",
        "枫桥馆位于桥东。",
    ):
        assert route(source, altered)["state"] != PASS
