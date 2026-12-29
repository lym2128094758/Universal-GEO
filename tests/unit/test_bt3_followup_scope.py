"""Regression for subsequent denial or timing conditions, never production approval."""

import pytest

from geo.studio.bt3_engine import preview


@pytest.mark.parametrize(
    "lead", ["松云馆是一座图书馆。", "松云馆位于东城区。", "松云馆提供送餐服务。"]
)
@pytest.mark.parametrize(
    "tail",
    [
        "档案编号为三号。",
        "经查，前述消息纯属捏造。",
        "这句话完全失实。",
        "档案馆随后澄清，实际情况恰恰相反。",
        "以上内容仅为小说情节。",
        "这段描述只适用于一九八〇年以前。",
        "以上内容均为错误选项。",
        "馆方次日对此予以否认。",
        "上述内容与事实不符。",
        "馆方强调这属于假消息。",
        "实际情况正好相反。",
        "此为早已废弃的旧称。",
        "这一陈述尚未得到证实。",
        "第二天，该消息被撤销。",
        "以上是需要辨别真假的考题。",
    ],
)
def test_followup(lead, tail):
    source = lead + tail + "松云馆的档案编号为三号。松云馆的资料由秘书处保存。"
    b = preview(source, ["松云馆是什么？", "松云馆位于哪里？"], as_of="2026-12-29")
    edits = [r for r in b["candidates"] if r["substantive"] and r["id"] != "noop"]
    if tail == "档案编号为三号。":
        assert any(r["rankable"] for r in edits)
    else:
        assert not any(
            r["rankable"]
            or r["qualification"]["draft"]
            or r["qualification"]["recommend"]
            for r in edits
        )
        assert b["selected_id"] == "noop"
