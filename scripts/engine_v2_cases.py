"""Fictitious cases. No live customer text, manual verdict or business outcome."""

import csv
import difflib
import html
import json
from pathlib import Path

from geo.studio.engine_delivery import STYLE, instructions, proof
from geo.studio.engine_v1 import OBJECTIVES, compile_plan, deterministic, manifest

SECTORS = [
    (
        "教育",
        "青禾研习班",
        "春季课程保留周三晚间的实验课。",
        "学员的课程调整申请在教务处登记，开课后不再办理。",
        "课程调整申请在哪里登记？",
        "春季课程何时安排实验课？",
    ),
    (
        "消费电子",
        "岚音耳机",
        "充电盒的白灯闪烁表示正在配对。",
        "耳机在关闭降噪的条件下续航为六小时，开启降噪时不适用。",
        "耳机续航在什么条件下为六小时？",
        "充电盒白灯闪烁表示什么？",
    ),
    (
        "工业设备",
        "河谷循环泵",
        "检修前必须断开循环泵电源。",
        "循环泵在水温为二十摄氏度时的额定流量为每小时三吨。",
        "循环泵额定流量对应的水温是多少？",
        "循环泵检修前需要做什么？",
    ),
    (
        "企业软件",
        "蓝桥协作台",
        "导出记录可在管理台查询。",
        "项目管理员可以导出成员清单，访客不能执行此操作。",
        "谁可以导出成员清单？",
        "导出记录在哪查询？",
    ),
    (
        "生活服务",
        "星桥维修站",
        "上门维修的预约取消入口位于订单详情页，师傅出发后该入口会关闭。",
        "改期成功后，新的上门时间以确认短信为准。",
        "上门维修的预约取消入口在哪里？",
        "改期后怎样确认新的上门时间？",
    ),
    (
        "旅游",
        "栖风观星馆",
        "观星馆的东门用于散客入场。",
        "观星平台只在周末开放，遇到检修暂停接待。",
        "观星平台何时开放？",
        "观星馆散客如何入场？",
    ),
]


def cases():
    for domain, name, a, b, q, k in SECTORS:
        yield (
            domain,
            "常规",
            name + "服务说明\n\n" + a + b + "\n\n如需核实安排，请以现场公告为准。",
            [q, k],
        )
        yield (
            domain,
            "专题",
            name
            + "常见问题说明\n\n本说明记录当前安排，历史版本另行保存。\n\n"
            + b
            + a
            + "\n\n若公告有更新，请先核对日期。",
            [k, q],
        )
    for i in range(3):
        yield "对照", "保留", "工作记录已归档。", ["交通怎么安排？", "如何领取钥匙？"]
        yield (
            "对照",
            "冲突",
            f"星河馆的开放时间为八点。星河馆的开放时间为{九[i]}。",
            ["星河馆的开放时间是什么？", "星河馆何时开门？"],
        )
        yield (
            "对照",
            "限定",
            "仅限已预约的访客申请办理。未带凭证的访客不能入场，但现场补办成功者除外。"
            + SECTORS[i][2],
            ["哪些访客不能入场？", "访客办理需要哪些凭证？"],
        )
        yield (
            "对照",
            "长稿",
            "\n\n".join(
                f"第{n}期维护记录由当班人员在交班前归档。资料仅供内部核对。"
                for n in range([32, 90, 390][i])
            )
            + "\n\n"
            + SECTORS[4][2]
            + SECTORS[4][3],
            list(SECTORS[4][-2:]),
        )


九 = ["九点", "十点", "十一点"]


def run(root):
    root.mkdir(exist_ok=True, parents=True)
    rows = []
    pages = []
    for i, (domain, kind, text, qs) in enumerate(cases()):
        doc = {"text": text, "format": "markdown", "frozen": []}
        plan = compile_plan(
            doc,
            {
                "queries": qs,
                "revision": 1,
                "stamp": "demo",
                "scope": "",
                "name": domain,
                "paused": False,
            },
            [],
            OBJECTIVES[0],
            False,
        )
        units = plan["actions"]
        options = []
        prompts = {}
        if units:
            ticket = manifest(plan, [u["slot"] for u in units])
            prompts = {
                style: instructions(plan, ticket, "语义", style) for style in STYLE
            }
            options = deterministic(plan, ticket)
        ready = [v for v in options if proof(plan, v["text"], doc)]
        chosen = next(
            iter(ready or [v for v in options if v["status"] == "REVIEW_REQUIRED"]),
            None,
        )
        after = chosen["text"] if chosen else text
        rows.append(
            {
                "id": i + 1,
                "sector": domain,
                "kind": kind,
                "length": len(text),
                "slots": len(units),
                "options": len(options),
                "reviewable": len(ready),
                "approved": 0,
            }
        )
        obj = {
            "原文": text,
            "诊断与策略": units or plan["reasons"],
            "指令": prompts,
            "实际候选": options,
            "核验与检索代理": chosen,
            "最终保留版本": text,
        }
        (root / f"case{i + 1}.json").write_text(
            json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8"
        )
        diff = "\n".join(
            difflib.unified_diff(text.splitlines(), after.splitlines(), lineterm="")
        )
        pages.append(
            f"<details><summary>{i + 1} · {domain} / {kind} · {len(text)} 字</summary>"
            + "".join(
                "<h3>" + label + "</h3><pre>" + html.escape(value) + "</pre>"
                for label, value in [
                    ("原文与最终保留版本", text),
                    (
                        "原句依据、推荐动作与限制",
                        json.dumps(obj["诊断与策略"], ensure_ascii=False, indent=2),
                    ),
                    ("专业指令", prompts.get("专业", "无可编辑原句")),
                    ("待审核候选", after),
                    ("逐行差异", diff),
                    (
                        "核验与逐问题覆盖变化",
                        json.dumps(
                            {
                                k: chosen[k]
                                for k in ("method", "wp13", "status", "why", "queries")
                            }
                            if chosen
                            else {},
                            ensure_ascii=False,
                            indent=2,
                        ),
                    ),
                ]
            )
            + "</details>"
        )
    (root / "index.html").write_text(
        "<meta charset=utf-8><title>完整文章对照</title><style>body{margin:4% auto;width:86%;max-width:1050px;font:17px/1.65 system-ui;color:#17354a}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f7fa;padding:16px}summary{padding:12px;cursor:pointer;border-bottom:1px solid #ccc}</style><h1>虚构业务文章核对</h1><p>未取得人工结论，全部保留原稿。正负变化只表示本地检索词面覆盖，不能视作答对率或商业结果。</p>"
        + "".join(pages),
        encoding="utf8",
    )
    with (root / "cases.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(len(rows), max(x["length"] for x in rows), sum(x["reviewable"] for x in rows))


if __name__ == "__main__":
    import sys

    run(Path(sys.argv[1]))
