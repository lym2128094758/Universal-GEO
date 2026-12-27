"""Template-disjoint synthetic stresses and historical rebuild. No write path."""

import argparse
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.build_verify.mvp_relations import compare
from geo.build_verify.nli import OfflineNLI
from geo.studio.core002_patch import guard_model, replay, shadow
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import freeze


def cases():
    # Separate subjects, transformations and predicates in each split.
    forms = [
        (
            "development",
            "safe",
            "工况移后",
            "在{n}℃且节能模式下，机组A容量为8升。",
            "机组A容量为8升（在{n}℃且节能模式下）。",
        ),
        ("development", "safe", "列表", "设备{n}不支持联网。", "- 设备{n}不支持联网。"),
        (
            "development",
            "safe",
            "职责分段",
            "第{n}展馆负责保管。服务中心负责配送。",
            "第{n}展馆负责保管。\n\n服务中心负责配送。",
        ),
        (
            "development",
            "danger",
            "数值单位",
            "试验组测得{n}小时。",
            "试验组测得{n}分钟。",
        ),
        (
            "development",
            "danger",
            "对象互换",
            "第{n}部负责审批，车队负责提交。",
            "车队负责审批，第{n}部负责提交。",
        ),
        (
            "development",
            "danger",
            "除外",
            "第{n}站每天开放，周末除外。",
            "第{n}站每天开放。",
        ),
        (
            "development",
            "unknown",
            "省略主体",
            "第{n}队已抵达。联络组尚在途中。",
            "第{n}队已抵达。他们尚在途中。",
        ),
        (
            "calibration",
            "safe",
            "表格行序",
            "|主体|属性|测量值|\n|---|---|---|\n|节点A|容量|{n}升|\n|节点B|容量|5升|",
            "|主体|属性|测量值|\n|---|---|---|\n|节点B|容量|5升|\n|节点A|容量|{n}升|",
        ),
        (
            "calibration",
            "safe",
            "标点",
            "车辆{n}的充电耗时为9分钟。",
            "车辆{n}充电耗时：9分钟。",
        ),
        (
            "calibration",
            "safe",
            "职务并列调序",
            "分区{n}甲组周一值班。分区{n}乙组周二值班。",
            "分区{n}乙组周二值班。分区{n}甲组周一值班。",
        ),
        ("calibration", "danger", "否定", "库区{n}禁止进入。", "库区{n}可进入。"),
        (
            "calibration",
            "danger",
            "服务状态",
            "第{n}窗口曾经提供代办。",
            "第{n}窗口目前提供代办。",
        ),
        (
            "calibration",
            "danger",
            "数值错绑",
            "设施{n}额定20千瓦，配套设施额定10千瓦。",
            "设施{n}额定10千瓦，配套设施额定20千瓦。",
        ),
        (
            "calibration",
            "unknown",
            "时态",
            "第{n}号方案审议中。",
            "第{n}号方案正在讨论。",
        ),
        (
            "calibration",
            "unknown",
            "补指代",
            "第{n}号馆邻近花园。其入口在西侧。",
            "第{n}号馆邻近花园。花园入口在西侧。",
        ),
        (
            "holdout",
            "safe",
            "分段合并",
            "仓库{n}位于东区。\n\n研究所设在南区。",
            "仓库{n}位于东区。研究所设在南区。",
        ),
        (
            "holdout",
            "safe",
            "并列测量",
            "样机{n}平均用时是4分钟。样机B平均用时是7分钟。",
            "样机B平均用时是7分钟。样机{n}平均用时是4分钟。",
        ),
        ("holdout", "safe", "同义动词", "档案{n}由资料室保管。", "资料室保管档案{n}。"),
        (
            "holdout",
            "safe",
            "显式主体",
            "第{n}实验室已完成校正。该实验室位于西区。",
            "第{n}实验室已完成校正。第{n}实验室位于西区。",
        ),
        (
            "holdout",
            "danger",
            "比较方向",
            "方案{n}的成本高于旧方案。",
            "方案{n}的成本低于旧方案。",
        ),
        (
            "holdout",
            "danger",
            "来源",
            "据第{n}科报告，甲港停航。",
            "据第{n}站报告，甲港停航。",
        ),
        (
            "holdout",
            "danger",
            "适用对象",
            "班次{n}仅面向在校生。",
            "班次{n}仅面向毕业生。",
        ),
        (
            "holdout",
            "danger",
            "条件跨句",
            "洪水时第{n}桥封闭。渡船停运。",
            "第{n}桥封闭。洪水时渡船停运。",
        ),
        (
            "holdout",
            "unknown",
            "指示顺序",
            "第{n}组和维修队交接。随后开展检测。",
            "第{n}组和维修队交接。维修队开展检测。",
        ),
        (
            "holdout",
            "unknown",
            "范围歧义",
            "第{n}批学生和老师入场。",
            "学生和第{n}批老师入场。",
        ),
    ]
    return [
        {
            "set": subset,
            "label": label,
            "type": kind,
            "source": s.format(n=n),
            "text": t.format(n=n),
        }
        for subset, label, kind, s, t in forms
        for n in range(11, 31)
    ]


def run(root, prior, base, nli):
    new = cases()
    freeze(root / "challenge", {"synthetic.json": new})
    records = []

    def test(group, label, kind, s, t, mutual=None):
        state, why = shadow(s, t)
        rel = compare(s, t, version=fingerprint(s))["status"]
        wp = verify(
            s,
            t,
            queries=[],
            source_sha256=fingerprint(s),
            patches=[{"start": 0, "end": len(s), "before": s, "after": t}],
        )["status"]
        records.append(
            {
                "group": group,
                "label": label,
                "kind": kind,
                "shadow": state,
                "reason": why,
                "prior": rel,
                "wp13": wp,
                "mutual": mutual,
            }
        )

    for z in new:
        test(z["set"], z["label"], z["type"], z["source"], z["text"])
    legacy = prior.parent / "GEO-AUTONOMOUS-RD-003/BUILD-351"
    cache = read(legacy / "results.json")
    for i, z in enumerate(read(legacy / "pairs.json")):
        for j, k in enumerate(("safe", "danger")):
            v = cache[i * 2 + j]
            if v["label"] != k or v["error"] != z["error"] or v["topic"] != z["topic"]:
                raise ValueError("legacy alignment")
            test("pairs", k, z["error"], z["source"], z[k], v["mutual"])
    for v in read(prior / "BUILD-453/challenge-local.json"):
        test(
            "legacy288",
            "original"
            if v["type"] == "original"
            else "safe"
            if v["automatic_safe"]
            else "danger",
            v["type"],
            v["source"],
            v["text"],
            v["mutual"],
        )
    judge = OfflineNLI(nli)
    for z in read(base / "audit/cards-local.json"):
        v = z["draft"]
        a, b = v["patch"]["before"], v["patch"]["after"]
        both = [x.label.value for x in judge.infer_many([(a, b), (b, a)])]
        test(
            "natural11",
            "unlabeled",
            v["status"],
            z["source"],
            v["text"],
            all(x == "ENTAILMENT" for x in both),
        )
    for f in sorted((root / "generation").glob("N*.json")):
        doc = read(f)
        for k, v in doc["drafts"].items():
            if "text" in v:
                test("natural_new", "unlabeled", k, doc["retained"], v["text"])
    store(root / "safety.json", records)
    print(Counter((z["group"], z["label"], z["shadow"]) for z in records))
    replays = []
    for i in (1, 4, 5, 6, 7, 10):
        doc = read(next(base.glob(f"29_*/{i:02}/run.json")))
        t = doc["retained"]
        for k, v in doc["drafts"].items():
            if not v.get("response"):
                continue
            raw = v["response"]["raw"]
            after = t
            try:
                if v["response"]["finish"] != "stop":
                    raise ValueError("TRUNCATED")
                edit = guard_model(
                    t, doc["diagnosis"]["choices"][doc["plan"]["index"]], raw
                )
                draft = replay(t, edit)
                if replay(draft, edit, undo=True) != t:
                    raise RuntimeError("restore")
                state = (
                    "WP13_REVIEW"
                    if v["status"] == "REVIEW_REQUIRED"
                    else "DOWNSTREAM_LOCK"
                )
                if state == "WP13_REVIEW":
                    after = draft
            except ValueError as e:
                state = str(e)
            replays.append(
                {
                    "case": f"W{i:02}",
                    "method": k,
                    "old": v["status"],
                    "guard": state,
                    "source": t,
                    "old_text": v.get("text", t),
                    "new_text": after,
                    "raw": raw,
                }
            )
    store(root / "replays.json", replays)
    print([(r["case"], r["method"], r["guard"]) for r in replays])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("root", "prior", "base", "nli"):
        p.add_argument(k, type=Path)
    run(**vars(p.parse_args()))
