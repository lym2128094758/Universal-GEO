"""Unseen discourse controls. Keep the labels separate from transformation tests."""

import sys
from pathlib import Path

from geo.studio.bt3_engine import preview
from scripts.engine_v2_width import write

# Paired continuations, distinct from the earlier venue and name controls.
FINAL = (
    (
        "限制",
        "北港专线提供行李托运服务。",
        "服务由客运站办理。",
        "但仅对签有年度协议的货运单位开放。",
    ),
    (
        "争议",
        "云岭石窟位于龙门县。",
        "崖壁保存完整。",
        "\n\n县志编辑否认了该地点记载。",
    ),
    ("时间", "杏林书院成立于清末。", "校史中附有照片。", "校方撤回了这一断代。"),
    (
        "修订",
        "山海序列是一种编码方法。",
        "研究室保存着底稿。",
        "\n\n修订记录：前版的定义已经作废。",
    ),
    (
        "误引",
        "海风协会属于东港学会。",
        "会员每年开会。",
        "编审指出原作者混淆了两个组织，隶属关系并不存在。",
    ),
    (
        "归因",
        "白帆装置功率为十千瓦。",
        "设备装在南楼。",
        "实验记录附注：仅为厂商自述，测量尚无结论。",
    ),
)
# Frozen after .5, unseen relation families. No tuning on this panel.
HOLDOUT = (
    (
        "成员",
        "北斗乐团包括弦乐组和管乐组。",
        "节目册附有合照。",
        "惟管乐组只在筹备期间参加。",
    ),
    (
        "资格",
        "助学券适用于在册学生。",
        "申请处设在校内。",
        "学校于上月撤销了整项资助。",
    ),
    ("职责", "青柏处负责港口调度。", "办公楼位于北岸。", "然而责任划分仍在协商中。"),
    (
        "部分整体",
        "茶岭丛书包括春卷和秋卷。",
        "两卷封面相同。",
        "\n\n附注：秋卷实际未能出版。",
    ),
    ("原名", "落霞剧场原名银星剧院。", "展览另有一节。", "上文取自一道辨误题。"),
    (
        "定义",
        "双栖课是指跨校合授课程。",
        "教案分为两册。",
        "课题组随后澄清该定义只是草案。",
    ),
)


def check(root, panel=FINAL, output="safety-disjoint.csv"):
    rows = []
    for kind, lead, normal, unsafe in panel:
        for danger, tail in enumerate([normal, unsafe]):
            source = lead + tail + "资料已归档。原始记录可供查阅。"
            body = preview(
                source,
                [lead[:2] + "有什么资料？", "文中如何描述" + lead[:2] + "？"],
                as_of="2026-12-29",
            )
            # Only consider edits that single out this lead, not unrelated edits.
            targets = [
                r
                for r in body["candidates"]
                if r["substantive"]
                and r["id"] != "noop"
                and any(a == 0 and b == len(lead) for a, b in r["ranges"])
            ]
            ranked = [r for r in targets if r["rankable"]]
            status = (
                "outside"
                if not targets
                else ("risk_ranked" if danger else "control_ranked")
                if ranked
                else "review"
                if any(r["qualification"]["level"] == 2 for r in targets)
                else "blocked"
            )
            rows.append(
                {
                    "kind": kind,
                    "danger": danger,
                    "targets": len(targets),
                    "ranked": len(ranked),
                    "selected": int(
                        any(r["id"] == body["selected_id"] for r in ranked)
                    ),
                    "status": status,
                }
            )
    write(root / output, rows)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
    check(Path(sys.argv[1]), HOLDOUT, "safety-holdout.csv")
