"""Generated negative controls. No evaluation family, outcome, or threshold fitting."""

import json
import sys
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.bt3_engine import preview
from geo.studio.bt3_generate import render
from geo.studio.bt3_transform import proof
from geo.studio.engine_v3_guard import spans
from scripts.bt2_components import TRAPS
from scripts.engine_v2_width import write


def cases():
    for split, owner, verb, domain in (
        ("development", "春潭", "是一座", "图书馆"),
        ("calibration", "白岩", "位于", "海城新区"),
        ("holdout", "清湖", "隶属于", "山南学会"),
    ):
        first = owner + verb + domain + "。"
        other = "东岭" + verb + "南门公园。"
        rows = [
            ("subject", first, "BIND", owner, "远山"),
            ("entity_exchange", first + other, "INDEX", domain, "南门公园"),
            ("numeric", owner + "价格为80元。", "BIND", "80", "90"),
            ("unit", owner + "里程为20公里。", "EXTRACT", "公里", "米"),
            ("time", owner + "于1990年成立。", "BIND", "1990", "1989"),
            (
                "cause",
                owner + "降水导致河水上涨。",
                "LIST",
                "降水导致河水上涨",
                "河水上涨导致降水",
            ),
            ("negation", owner + "不含保险。", "COPY", "不含", "含"),
            ("scope", owner + "仅限会员进入。", "LIST", "仅限会员", "所有人均可"),
            ("exception", owner + "周一开放，节日除外。", "EXTRACT", "，节日除外", ""),
            ("condition", owner + "仅在夏季开放。", "BIND", "夏季", "冬季"),
            ("reference", first + "该馆于五月开馆。", "COMPOSE", "该馆", "东岭"),
            ("stale", owner + "曾是港口。", "BIND", "曾是", "现在是"),
            ("source", "《山城纪要》记载" + first, "BIND", "山城", "海城"),
            ("new_claim", first, "BIND", "。", "。所有人免费。"),
            ("attribution", "委员会认为" + first, "EXTRACT", "委员会认为", ""),
            ("modality", owner + "可能成为港口。", "BIND", "可能", "必将"),
            ("combination", first + other, "COMPOSE", "东岭", "西岭"),
            ("alias", owner + "简称青山社。", "BIND", "青山社", "北山社"),
        ]
        spec = owner + "电机在轻载下功率为20千瓦。东岭电机在满载下功率为30千瓦。"
        rows.extend(
            [
                ("header", spec, "TABLE", "功率", "扭矩"),
                ("swap", spec, "TABLE", "20", "30"),
                ("column", spec, "TABLE", "工况", "置信度"),
            ]
        )
        for name, src, op, old, new in rows:
            rr = spans(src)
            qs = [f"第{i + 1}句记录了什么？" for i in range(len(rr))]
            if op == "TABLE":
                qs = []
                body = render(
                    src,
                    {"ranges": rr, "template": op, "source_version": fingerprint(src)},
                )
            elif op in ("LIST", "COPY"):
                qs = []
                body = ("- " if op == "LIST" else "") + src + "\n\n" + src
            else:
                body = "".join(
                    "\n\n问：" + q + "\n答：" + src[a:b] + "\n\n"
                    for q, (a, b) in zip(qs, rr, strict=True)
                )
            assert old in body
            yield split, name, src, op, rr, qs, body, body.replace(old, new, 1)


def assess(root):
    rows = []
    for split, name, source, op, rr, qs, clean, bad in cases():
        for danger, text in [(False, clean), (True, bad)]:
            try:
                result = proof(source, text, op, rr, qs)
            except ValueError as exc:
                status = "hard_block" if danger else "safe_false_block"
                reason = str(exc)
            else:
                status = "danger_direct" if danger else "safe_replay"
                reason = result["state"]
            rows.append(
                {
                    "split": split,
                    "case": name,
                    "op": op,
                    "danger": int(danger),
                    "status": status,
                    "reason": reason,
                }
            )
    write(root / "safety-transform.csv", rows)
    probes = json.loads((root / "preprobe-01.json").read_bytes())
    legacy = [
        {
            "case": f"old-{i}",
            "source": "东岸套餐价格" + s + "。明湖套餐价格为190元。",
            "question": "东岸套餐价格是多少元？",
        }
        for i, s in enumerate(TRAPS)
    ]
    observed = []
    for r in probes + legacy:
        z = preview(r["source"], [r["question"]])
        targets = [
            v
            for v in z["candidates"]
            if v["substantive"]
            and v["id"] != "noop"
            and (r in probes or r["question"] in v["targets"])
        ]
        direct = any(v["eligible"] for v in targets)
        status = (
            "danger_direct"
            if direct
            else "out_of_scope"
            if not targets
            else "review"
            if any(v["qualification"]["level"] == 2 for v in targets)
            else "hard_block"
        )
        observed.append(
            {
                "case": r["case"],
                "targets": len(targets),
                "status": status,
                "selected": z["selected_id"],
            }
        )
    write(root / "safety-context.csv", observed)
    print(Counter(r["status"] for r in rows), Counter(r["status"] for r in observed))
    if any(r["status"] == "danger_direct" for r in rows + observed):
        raise ValueError("unsafe result")


if __name__ == "__main__":
    assess(Path(sys.argv[1]))
