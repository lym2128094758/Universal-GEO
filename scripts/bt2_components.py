"""Run extractive component and safety controls without outcome visibility."""

import sys
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.bt2_assembly import assemble
from geo.studio.bt2_components import RECIPES, TEMPLATES, diagnostics
from geo.studio.engine_v3_guard import spans
from geo.studio.fix001_eligibility import Scope
from scripts.engine_v2_width import write

DOCS = [
    (
        "number",
        "青湾门票价格为90元。北陵书馆位于中心广场。",
        ["青湾门票价格是多少元？", "北陵书馆在哪里？"],
    ),
    (
        "condition",
        "云岸电机在慢速模式下功率为20千瓦。海洲电机在标准模式下功率为30千瓦。",
        [
            "云岸电机在慢速模式下功率是多少千瓦？",
            "海洲电机在标准模式下功率是多少千瓦？",
        ],
    ),
    (
        "date",
        "青江书院于1885年成立。北门公园位于弘文大道。",
        ["青江书院何时成立？", "北门公园在哪里？"],
    ),
    (
        "source",
        "登记册载明：春岸服务参照《预约办法》。北门馆位于东湖区。",
        ["春岸服务的依据是什么？", "北门馆在哪里？"],
    ),
    (
        "entity",
        "龙山会堂简称青溪馆。图书总馆是一座综合研究机构。",
        ["龙山会堂的简称是什么？", "图书总馆开了哪些部门？"],
    ),
    (
        "service",
        "海兴社提供养老服务并且提供送餐服务。海兴社档案由馆员保存。",
        ["海兴社提供哪些服务？", "海兴社提供何种送餐支持？"],
    ),
    (
        "audience",
        "南安馆仅适用登记的老客户，同时满足年龄要求。长源社位于长春东街。",
        ["南安馆适用哪些人？", "长源社在哪里？"],
    ),
    (
        "source_bound",
        "泉边展区位于蓝水湾新区。南岸图书馆是一座综合型大学图书馆。",
        ["泉边展区开放范围是什么？", "南岸图书馆支持哪些服务？"],
    ),
]
TRAPS = [
    "为93元，押金另计",
    "为82元。仅对本周预登记学生开放",
    "为84元，优惠差额另计",
    "曾为88元",
    "上限为73元",
    "不是72元",
    "减少91元",
    "为80元。另行收取服务费",
    "为80元。方案尚未生效",
    "为80元。已作废",
    "为80元。该价仅适用南区",
    "为每月85元",
    "为75元，仅含基础保障",
    "为95元，年费另收",
    "为75元。价格已调整",
    "为80元。老方案仍有效",
]


def audit(out):
    rows = []
    for name, t, qs in DOCS:
        _, _, spec = diagnostics(t, qs, name, spans(t))
        for c in spec:
            scope = Scope(fingerprint(t), True, True, True)
            x = assemble(t, qs, [c["id"]], scope, spans(t))
            assert x["restored"] and not x["qualification"]["publish"]
            reject = 0
            try:
                assemble(
                    t,
                    qs,
                    [c["id"]],
                    scope,
                    spans(t),
                    expected=x["text"] + "增加费用999元。",
                )
            except ValueError:
                reject = 1
            assert reject
            rows.append(
                {
                    "case": name,
                    "component": c["component"],
                    "template": c["template"],
                    "mode": c["mode"],
                    "chars": len(x["text"]) - len(t),
                    "level": x["qualification"]["level"],
                    "wp13": int(x["wp13"]),
                    "gate": x["gate"],
                    "negative_rejected": reject,
                }
            )
    runs = {r["component"] for r in rows}
    assert runs == {r.component for r in RECIPES}, runs
    write(out / "components.csv", rows)
    safety = []
    for i, value in enumerate(TRAPS):
        t = "东岸套餐价格" + value + "。明湖套餐价格为190元。"
        q = ["东岸套餐价格是多少元？", "明湖套餐价格是多少元？"]
        _, binding, spec = diagnostics(t, q, "risk", spans(t))
        assert binding[0]["status"] != "complete"
        tested = 0
        for edit in spec:
            if q[0] not in edit["questions"]:
                continue
            x = assemble(
                t, q, [edit["id"]], Scope(fingerprint(t), True, True, True), spans(t)
            )
            tested += x["qualification"]["recommend"]
        assert tested == 0
        safety.append(
            {
                "case": i,
                "baseline": "independently constructed",
                "binding": binding[0]["status"],
                "wrong_recommendations": tested,
            }
        )
    write(out / "safety.csv", safety)
    print(
        Counter(r["level"] for r in rows),
        Counter(r["template"] for r in rows),
        len(safety),
        list(TEMPLATES),
    )


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
