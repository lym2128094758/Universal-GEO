from copy import deepcopy

import pytest

from geo.studio.bt5_workbench import _check, _prepare, evidence_options
from geo.studio.core002_patch import replay
from geo.studio.review001 import alternatives, verify, warnings
from tests.unit.test_bt5_workbench import PLAN

S = "甲馆位于长沙。乙馆位于上海。丙馆位于杭州。"
Q = ["乙馆位于哪里？"]


def test_round_trip():
    rows = alternatives(S, Q)
    assert set(rows) == {"MOVE", "FOCUS", "MID"}
    for key, r in rows.items():
        assert verify(S, Q, r)
        assert not verify(S, ["丙馆在哪里？"], r)
        assert r["text"] != S and replay(r["text"], r["operation"], undo=True) == S
        assert not verify(S, Q, r | {"approved": True})
        x = deepcopy(r)
        x["range"][1] -= 1
        assert not verify(S, Q, x)
        assert not verify(S, Q, r | {"text": S})
        if key != "MOVE":
            assert r["text"].replace("\n", "") == S


@pytest.mark.parametrize(
    "source",
    [
        "甲馆位于长沙。乙馆位于上海。该馆另付门票。",
        "甲馆位于长沙。乙馆位于上海。其他地区另有说明。上述地址已作废。",
        "甲馆位于长沙。乙馆位于上海。\n\n但仍在装修。",
        "甲馆位于长沙。乙馆位于上海。乙馆位于上海。",
        "甲馆位于长沙。乙馆位于上海。这个地址不再有效。",
    ],
)
def test_no_move_for_detached_context(source):
    assert "MOVE" not in alternatives(source, Q)


def test_no_edit_for_markup_or_irrelevant():
    assert not alternatives("# " + S, Q)
    assert set(alternatives(S, ["门票单价？"])) <= {"MID"}
    assert alternatives("乙馆位于上海。", Q) == {}


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("参加过", "通过"),
        ("参加过", "参 加 并 通 过"),
        ("不含", "包含"),
        ("118元", "1180元"),
        ("每期", "每周"),
        ("一次", "两次"),
        ("2026年秋季", "2026年春季"),
        ("仅限", "不限"),
        ("不保证", "保证"),
        ("未获许可", "已获许可"),
        ("无须测评", "须测评"),
    ],
)
def test_changed_qualifier(a, b):
    s = "甲组课程" + a + "。乙组另行说明。"
    x = _check(s, s.replace(a, b), ["甲组课程怎样？"], {})
    assert x["state"] == "HARD_BLOCK" and x["proof"]["clause_alerts"]
    assert not x["proof"]["reviewable"] and not x["authorized_for_save"]


def test_protected_swap_and_splitting():
    a = "甲班仅限参加过测评。乙班仅限通过测评。"
    assert warnings(a, "乙班仅限参加过测评。甲班仅限通过测评。")
    assert not warnings(a, a.replace("。", "。\n\n"))
    assert not warnings(a, "乙班仅限通过测评。甲班仅限参加过测评。")


def test_workbench_no_approval_and_frozen():
    x = evidence_options(S, Q)
    assert x["suggestion"] == "MOVE"
    for r in x["options"].values():
        assert not r["approved"] and not r["publish"] and r["reviewable"]
        assert _check(S, r["text"], Q)["state"] == r["state"]
    with pytest.raises(PermissionError):
        _prepare(
            PLAN | {"frozen": [[0, 2]]},
            {"action": "evidence_options", "mode": "deep", "selection": "auto"},
        )


def test_exact_qa_label_is_not_a_new_price():
    s = "青云套餐价格为100元。红枫套餐价格为350元。"
    qs = ["青云套餐价格是多少元？", "红枫套餐价格是多少元？"]
    t = (
        "问："
        + qs[0]
        + "\n答："
        + s[: s.index("。") + 1]
        + "\n\n"
        + s[s.index("。") + 1 :]
    )
    assert not _check(s, t, qs)["proof"]["clause_alerts"]
    for bad in (
        t.replace("100", "101"),
        t.replace("答：", "答：最低"),
        t.replace(qs[0], "谁能保证？"),
    ):
        assert _check(s, bad, qs)["state"] == "HARD_BLOCK"


@pytest.mark.parametrize(
    "heading",
    ["要点：", "段落要点：", "## 原文要点", "分项说明：", "提要：", "核对要点：\n- "],
)
def test_only_lossless_controlled_headings(heading):
    original = "公示栏位于入口。青桐甲套餐100元，青桐乙套餐200元。"
    expanded = (
        heading
        + ("" if heading.endswith("- ") else "\n")
        + "青桐甲套餐100元，青桐乙套餐200元。\n\n公示栏位于入口。"
    )
    if heading != "提要：":
        assert not _check(original, expanded, [], {})["proof"]["clause_alerts"]
    for text in (
        expanded.split("\n\n")[0],
        expanded.replace("100元", "200元"),
        expanded.replace("甲套餐", "丙套餐"),
        expanded.replace(heading, "仅限下周："),
        expanded + "\n青桐甲套餐100元，青桐乙套餐200元。",
    ):
        assert _check(original, text, [], {})["state"] == "HARD_BLOCK"
