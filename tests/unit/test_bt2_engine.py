from geo.studio.bt2_engine import preview
from geo.studio.bt2_select import policies

T = "青山公园位于北馆二楼。春云套票价格为20元。"
Q = ["青山公园在哪里？", "春云套票价格是多少元？"]


def test_joint_render_and_typed_selection():
    z = preview(T, Q)
    match = next(r for r in z["candidates"] if r["id"] == z["selected_id"])
    assert match["operation"] == "joint"
    assert (
        match["text"] != T
        and match["eligible"]
        and match["restored"]
        and match["substantive"]
    )
    assert match["candidate"]["candidate_id"] == match["id"]
    assert all(q in match["text"] for q in Q)
    chosen, _ = policies(z, "demo")
    assert chosen["NEW"] == match["id"]
    assert chosen["COMMON_FIXED"] in {
        r["id"] for r in z["candidates"] if r["rankable"] and r["operation"] == "E06"
    }


def test_frozen_does_not_generate_components():
    z = preview(T, Q, frozen=[(0, 2)])
    assert z["selected_id"] == "noop"
    assert not z["components"]
    assert not any(x["substantive"] and x["eligible"] for x in z["candidates"])


def test_inherited_and_components_share_new_premise_guard():
    from scripts.bt2_components import TRAPS

    qs = ["东岸套餐价格是多少元？", "明湖套餐价格是多少元？"]
    for sentence in TRAPS:
        source = "东岸套餐价格" + sentence + "。明湖套餐价格为190元。"
        z = preview(source, qs)
        assert not any(
            r["eligible"] and qs[0] in r["targets"] for r in z["candidates"]
        ), sentence
    z = preview("东岸套餐价格为80元。老方案仍有效。明湖套餐价格为190元。", qs)
    row = next(r for r in z["candidates"] if r["id"] == "bound-0")
    assert "CURRENT_QA_PREMISE_UNPROVEN" in row["proof"]["reasons"]
    assert row["candidate"]["qualification_level"] == 2
