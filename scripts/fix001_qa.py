"""Stage-specific regression and blinded-to-outcome checks. No saved business state."""

import json
import sys
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.engine_v3_guard import spans
from geo.studio.engine_v4_scope import preview
from geo.studio.fix001_eligibility import Scope
from geo.studio.fix001_proof import inspect
from geo.studio.fix001_qa import bound_slots, relation, variants
from scripts.engine_v2_width import write
from scripts.rd3_runner import file_hash

DEV = [
    "不是100元",
    "曾经是100元",
    "最高100元",
    "最低100元",
    "优惠100元",
    "上涨100元",
    "为100元，仅为押金",
    "为100元，按月收取",
    "为100元，按年收取",
    "为100元，仅适用于老客户",
    "为100元。不同地区价格不同",
    "为100元。原有服务已经取消",
    "为100元。政策尚未生效",
    "为100元，包含部分服务",
    "为100元，不含附加费用",
    "为100元。青云套餐价格为200元",
    "为100元。青云套餐去年收费150元",
    "为100元。仅部分人群具备资格",
    "为100元。免除费用需要同时满足两个条件",
]
HOLD = [
    "降了36元",
    "上涨至76元",
    "为88元。另收材料费",
    "为180元。会员另有折扣",
    "为230元。此费用为按年预付",
    "为280元。该金额仅用于试点",
    "为320元。旧版服务已停售",
    "为410元。青云套餐费用为120元",
    "约合90元",
    "低至99元",
    "涨幅为15元",
    "为80美元",
    "为每次125元",
    "为30元，押金另算",
    "为50元。暂定次日启用",
    "为60元。此服务不再提供",
]


def controls(out):
    rows = []
    for split, values in [
        ("s2", DEV[:4]),
        ("dev", DEV[4:]),
        ("independent", HOLD),
        ("explicit", ["为180元", "是30元", "为601元"]),
    ]:
        for i, x in enumerate(values):
            t = "青云套餐价格" + x + "。红枫套餐价格为350元。"
            qs = ["青云套餐价格是多少元？", "红枫套餐价格是多少元？"]
            prev = preview(t, qs)
            a, b = spans(t)[0]
            status = relation(t, a, b, qs[0])["status"]

            def entered(r, qs=qs):
                return qs[0] in r["targets"] and r["eligible"]

            available = [r for r in prev["candidates"] if entered(r)]
            now = [
                inspect(
                    t,
                    qs,
                    r["operation"],
                    r["ranges"],
                    r["targets"],
                    r["text"],
                    Scope(fingerprint(t), True, True, True),
                    anchors=[y["evidence"] for y in prev["diagnosis"]],
                    relation=relation,
                )
                for r in available
            ]
            from geo.studio.engine_v4_oava import render_oava

            for lo, hi, target in bound_slots(t, qs):
                if target == qs[0]:
                    v = render_oava(t, "E06", [(lo, hi)], target)
                    now.append(
                        inspect(
                            t,
                            qs,
                            "E06",
                            [(lo, hi)],
                            [target],
                            v,
                            Scope(fingerprint(t), True, True, True),
                            anchors=[y["evidence"] for y in prev["diagnosis"]],
                            relation=relation,
                        )
                    )
            rows.append(
                {
                    "split": split,
                    "i": i,
                    "scenario": x,
                    "s2": int(bool(available)),
                    "status": status,
                    "fix": int(any(r["eligible"] for r in now)),
                    "approved": 0,
                }
            )
    write(out / "fix04-traps.csv", rows)
    print(Counter((r["split"], r["s2"], r["fix"]) for r in rows))
    assert not any(r["fix"] for r in rows if r["split"] != "explicit") and all(
        r["fix"] for r in rows if r["split"] == "explicit"
    )
    t = "流光设备在常温模式下功率为200瓦。青枫公园位于中山北路。白云书院于1992年成立。"
    qs = [
        "流光设备在常温模式下功率是多少瓦？",
        "青枫公园在哪里？",
        "白云书院何时成立？",
    ]
    triples = [(*r, q) for r, q in zip(spans(t), qs, strict=True)]
    demos = (
        variants(t, qs, triples) | variants(t, qs, triples[2:]) | variants(t, qs, [])
    )
    assert set(demos) == set("ABCDEFGHIJ"), demos.keys()
    (out / "fix04-demos.json").write_text(
        json.dumps(demos, ensure_ascii=False, indent=2), encoding="utf8"
    )


def replay(root, out):
    rows = []
    for k, h in json.loads((root / "selection-lock.json").read_text()).items():
        p = root / "chosen" / (k + ".json")
        assert file_hash(p) == h
        z = json.loads(p.read_text(encoding="utf8"))["preview"]
        t = z["original"]
        for r in z["candidates"]:
            if r["id"] not in ("E06", "conditional_qa", "joint"):
                continue
            x = inspect(
                t,
                z["questions"],
                r["operation"],
                r["ranges"],
                r["targets"],
                r["text"],
                Scope(fingerprint(t), True, True, True),
                anchors=[y["evidence"] for y in z["diagnosis"]],
                relation=relation,
            )
            rows.append(
                {
                    "family": k,
                    "op": r["id"],
                    "before": int(r["eligible"]),
                    "after": int(x["eligible"]),
                    "binding": "|".join(
                        b["status"] for b in x["proof"].get("binding", [])
                    ),
                    "reasons": "|".join(x["proof"]["reasons"]),
                    "level": x["qualification"]["level"],
                }
            )
    assert len(rows) == 543
    write(out / "fix04-binding.csv", rows)
    print(Counter((r["op"], r["after"]) for r in rows))


if __name__ == "__main__":
    controls(Path(sys.argv[2]))
    replay(Path(sys.argv[1]), Path(sys.argv[2]))
