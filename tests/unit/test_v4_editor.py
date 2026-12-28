import json

import pytest

from geo.studio.engine_v4 import CARDS, compile_slot, optimize, paste
from geo.studio.engine_v4_layout import qed
from geo.studio.rd4_interventions import arms

T = "中心设有阅览室。甲设备在节能模式下功率为100瓦。乙设备在普通模式下功率为200瓦。甲设备又称甲型仪器。根据《操作规程》，甲设备仅适用于成人。"
Q = [
    "甲设备在节能模式下功率是多少瓦？",
    "乙设备在普通模式下功率是多少瓦？",
    "甲设备又称什么？",
    "甲设备仅适用于谁？",
]


def test_twelve_preserve_or_stop():
    preview = optimize(T, Q)
    rows = {z["id"]: z for z in preview["candidates"]}
    assert set(rows) == {"noop", *CARDS}
    assert rows["E06"]["text"] == arms(T, Q)[1]["E06"]["text"]
    for name in CARDS:
        r = rows[name]
        assert (
            r["text"] != T
            and r["prompt"]
            and all(T[a:b] in r["text"] for a, b in r["ranges"])
        )
        assert not r["authorized_for_save"]
        assert r["proof"]["state"] == "AUTO_PASS"
        assert not r["eligible"] or r["wp13"] and r["gate"] == "PASS"
        with pytest.raises(ValueError):
            compile_slot(T, Q, name, r["ranges"], frozen=[(0, 1)])
    assert rows[preview["selected_id"]]["eligible"]
    assert len(optimize(T, Q, frozen=[(0, 1)])["candidates"]) == 1
    assert len(optimize(T, ["未知项目？"])["candidates"]) == 1


def test_untrusted_paste_and_external_grant():
    row = next(x for x in optimize(T, Q)["candidates"] if x["id"] == "E06")
    with pytest.raises(PermissionError):
        compile_slot(T, Q, "E06", row["ranges"], external=True)
    with pytest.raises(PermissionError):
        compile_slot(
            T, ["客户电话？"], "E06", row["ranges"], external=True, granted=True
        )
    assert "授权" in compile_slot(
        T, Q, "E06", row["ranges"], external=True, granted=True
    )
    v = paste(
        T,
        Q,
        "E06",
        json.dumps([{"slot": 1, "text": "甲设备在节能模式下功率为700瓦。"}]),
    )
    assert (
        not v["candidates"][-1]["eligible"]
        and v["candidates"][-1]["proof"]["state"] == "HARD_BLOCK"
    )
    with pytest.raises(ValueError):
        paste(T, Q, "E06", '[{"slot":true,"text":"甲"}]')
    with pytest.raises(ValueError):
        optimize(T, Q, extra=" ")


def test_qed_missing_is_not_zero():
    assert qed(T, Q[0], T.split("。")[1])["qa_distance"] is None
    with pytest.raises(ValueError):
        qed(T, Q[0], "不在正文")
