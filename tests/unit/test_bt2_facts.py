from geo.studio.bt2_facts import build


def test_anchor_exactness_conflict_and_expiry():
    text = "东泽装置功率为30瓦。东泽装置功率为40瓦。授权方案有效至2021年5月7日。"
    rows = build(text, "x", authorized_spans=[(0, 13)], as_of="2026-12-29")
    for f in rows["facts"]:
        assert text[slice(*f["source_span"])] == f["text"]
    assert [f["review_state"] for f in rows["facts"]][:2] == ["conflict", "conflict"]
    assert rows["facts"][2]["review_state"] == "expired"
    assert not any(x["proven"] for x in rows["edges"])


def test_model_suggestions_cannot_grant():
    t = "测试设备在标准模式下功率为28瓦。"
    x = build(
        t,
        "x",
        model_claims=[
            {"span": [0, len(t)], "quote": t, "type": "operating_condition"},
            {"span": [0, len(t)], "quote": "伪造", "type": "operating_condition"},
        ],
    )
    assert len(x["suggestions"]) == 1
    assert (
        not x["facts"][0]["authorization"] and not x["suggestions"][0]["authorization"]
    )


def test_conditions_and_revocation():
    t = "原方案仅适用老客户，并且同时满足登记条件。原方案已撤销。"
    x = build(t, "x")
    assert {e["kind"] for e in x["edges"]} >= {
        "eligible_people",
        "conjunction",
        "revocation",
    }
