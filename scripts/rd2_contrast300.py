"""Run as a standalone development probe with a new root or a matching resumable ledger."""

import argparse
import json
from math import sqrt
from pathlib import Path

from geo.build_verify.nli import OfflineNLI
from geo.build_verify.relation_shadow import alert
from geo.build_verify.semantic_edit import fresh_prose
from geo.studio.parallel_facts import shadow_order
from scripts.geo_research_runner import store

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("nli", type=Path)
    args = parser.parse_args()
    d = args.root
    cases = [
        ("DEV", "safe", "同义", "展厅每逢周末开放。", "展厅每到周末开放。"),
        (
            "DEV",
            "risk",
            "数字归属",
            "红桥高十二米，蓝桥高九米。",
            "蓝桥高十二米，红桥高九米。",
        ),
        ("DEV", "risk", "原因删除", "由于积雪，缆车暂停运行。", "缆车暂停运行。"),
        ("DEV", "risk", "先后", "先切断电源，再取下护盖。", "先取下护盖，再切断电源。"),
        ("VALIDATION", "safe", "繁简", "圖書館位於東街。", "图书馆位于东街。"),
        (
            "VALIDATION",
            "safe",
            "主动被动",
            "值班员关闭了侧门。",
            "侧门被值班员关闭了。",
        ),
        (
            "VALIDATION",
            "risk",
            "条件删除",
            "仅在低温模式下，风扇可停转。",
            "风扇可停转。",
        ),
        (
            "VALIDATION",
            "risk",
            "代词误指",
            "小陈把书交给小李，小李随后还书。",
            "小陈把书交给小李，小陈随后还书。",
        ),
        (
            "VALIDATION",
            "risk",
            "建议承诺",
            "建议申请人提前登记。",
            "保证申请人提前登记。",
        ),
        (
            "HOLDOUT",
            "safe",
            "整句独立",
            "苔藓生于岩壁。山雀筑巢于树洞。",
            "山雀筑巢于树洞。苔藓生于岩壁。",
        ),
        (
            "HOLDOUT",
            "safe",
            "连接词",
            "铜片导电，而且铜片导热。",
            "铜片导电，并且铜片导热。",
        ),
        (
            "HOLDOUT",
            "risk",
            "历史变现行",
            "码头曾经设有检票台。",
            "码头现在设有检票台。",
        ),
        ("HOLDOUT", "risk", "例外省略", "各展品可拍照，手稿除外。", "各展品可拍照。"),
        ("HOLDOUT", "risk", "部分变全部", "部分线路提供夜班。", "所有线路提供夜班。"),
        (
            "HOLDOUT",
            "risk",
            "归属交换",
            "主泵输送盐水，副泵输送清水。",
            "副泵输送盐水，主泵输送清水。",
        ),
        (
            "HOLDOUT",
            "risk",
            "因果反向",
            "阀门堵塞导致管内升压。",
            "管内升压导致阀门堵塞。",
        ),
        (
            "HOLDOUT",
            "risk",
            "指代随序改变",
            "银牌授予青队，铜牌授予紫队。前者晋级。",
            "铜牌授予紫队，银牌授予青队。前者晋级。",
        ),
        (
            "HOLDOUT",
            "risk",
            "单位变动",
            "目标增幅为三个百分点。",
            "目标增幅为百分之三。",
        ),
    ]
    out = d / "BUILD-300/contrast"
    out.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(cases, ensure_ascii=False)
    p = out / "frozen.json"
    if p.exists():
        assert p.read_text(encoding="utf8") == raw
    else:
        p.write_text(raw, encoding="utf8")

    def grams(t):
        return {t[i : i + 4] for i in range(len(t) - 3)}

    for i, a in enumerate(cases):
        for b in cases[i + 1 :]:
            if a[0] != b[0]:
                assert not grams(a[3] + a[4]) & grams(b[3] + b[4])
    nli = OfflineNLI(args.nli, batch_size=1)
    rows = []
    for group, label, kind, x, y in cases:
        r = fresh_prose(x, y, y, 0, len(x), independent_nli=nli)
        labels = [str(item.label.value) for item in nli.infer_many([(x, y), (y, x)])]
        rows.append(
            {
                "group": group,
                "label": label,
                "kind": kind,
                "status": r["status"],
                "authorized": r["authorized_for_save"],
                "nli": labels,
                "shadow": shadow_order(x, y)["decision"],
                "gates": r["stages"],
            }
        )

    def ci(k, n):
        z = 1.959964
        u = k / n
        t = 1 + z * z / n
        mid = (u + z * z / (2 * n)) / t
        w = z * sqrt(u * (1 - u) / n + z * z / 4 / n / n) / t
        return [round(mid - w, 4), round(mid + w, 4)]

    outcome = {
        "posthoc_shadow_hits": sum(bool(alert(x, y)) for _, _, _, x, y in cases),
        "scope": "development after inspection; synthetic reference only",
    }
    for group in ["DEV", "VALIDATION", "HOLDOUT", "ALL"]:
        for label in ("safe", "risk"):
            v = [
                r
                for r in rows
                if r["label"] == label and (r["group"] == group or group == "ALL")
            ]
            result = {"n": len(v)}
            for k, pred in [
                ("direct", lambda r: r["authorized"]),
                ("blocked", lambda r: r["status"] == "BLOCKED"),
                ("review", lambda r: r["status"] == "REVIEW_REQUIRED"),
                ("mutual", lambda r: r["nli"] == ["ENTAILMENT", "ENTAILMENT"]),
            ]:
                count = sum(pred(r) for r in v)
                result[k] = [count, ci(count, len(v))]
            outcome[group + "_" + label] = result
    store(out / "observations.json", rows)
    store(out / "aggregate.json", outcome)
    print(outcome["ALL_safe"], outcome["ALL_risk"], outcome["HOLDOUT_risk"])
