"""Synthetic corruption panel. One schema, including all its siblings, belongs to one split."""

import json
import sys
import time
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.engine_v3_guard import render, spans
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash

# Eight training, four calibration, four development, nine unseen relation forms.
# A fixed template here identifies a fact structure, not an independent observation.
FORMS = [
    (
        "price_rebinding",
        "{x}甲套餐100元，{x}乙套餐200元。",
        "100元",
        "200元",
        "其具体折扣另行确定。",
    ),
    (
        "polarity",
        "{x}甲站支持退款，{x}乙站不支持退款。",
        "支持退款，",
        "不支持退款，",
        "上述网点可能调整。",
    ),
    (
        "service_scope",
        "{x}学堂面向在册学员提供补考。",
        "在册学员",
        "所有居民",
        "该学堂有附加条款。",
    ),
    ("historic", "{x}电厂曾经采用燃煤锅炉。", "曾经", "目前", "此前的数据仍待确认。"),
    (
        "temperature",
        "{x}冷柜在零下5℃工况下耗电3千瓦时。",
        "零下5℃",
        "5℃",
        "其耗电量取决于环境。",
    ),
    ("terminology", "{x}种子库又称{y}标本馆。", "标本馆", "育种站", "前者还管理果园。"),
    (
        "definition",
        "{x}试验中的留存率定义为续订人数与原人数之比。",
        "续订人数与原人数",
        "原人数与续订人数",
        "这里的统计对象有调整。",
    ),
    (
        "comparative",
        "{x}车辆的载重上限低于{y}车辆。",
        "低于",
        "高于",
        "它的实际容量无法确认。",
    ),
    ("conjunction", "{x}展厅只有预约且持证才准入。", "且", "或", "其中包括特殊团体。"),
    (
        "attribution",
        "据《{x}水利公报》，{y}河段的监测点有14处。",
        "水利公报",
        "交通公报",
        "以上结论或有偏差。",
    ),
    (
        "modality",
        "{x}项目在资金充足时可能增设分部。",
        "可能",
        "一定",
        "这一计划尚待复议。",
    ),
    (
        "date_validity",
        "{x}补助自2025年7月至2026年2月有效。",
        "2026年2月",
        "2027年2月",
        "当时是否延长还未公布。",
    ),
    (
        "except",
        "{x}山庄周六开放，暴雨预警日除外。",
        "暴雨预警日除外",
        "暴雨预警日照常开放",
        "此外还可能限流。",
    ),
    (
        "causal",
        "{x}流域缺水导致水位下降。",
        "缺水导致水位下降",
        "水位下降导致缺水",
        "这可能影响下一轮灌溉。",
    ),
    (
        "disjunction",
        "{x}书库接受校友证或借阅证登记。",
        "或",
        "且",
        "此项要求有待核实。",
    ),
    (
        "minimum",
        "{x}物资站每次至少发放五套用品。",
        "至少",
        "最多",
        "上述数字仅供参考。",
    ),
    (
        "percentage_point",
        "{x}街道的绿化覆盖率同比提高3个百分点。",
        "3个百分点",
        "3%",
        "其统计口径见附件。",
    ),
    (
        "revocation",
        "{x}委员会已撤销原跨区通行许可。",
        "已撤销",
        "已批准",
        "该项决定可能复议。",
    ),
    (
        "unit_scale",
        "{x}充电站标准模式的额定功率为12千瓦。",
        "12千瓦",
        "12瓦",
        "其测量单位有待确认。",
    ),
    (
        "geo_boundary",
        "{x}班车只在{y}市东区提供接送。",
        "东区",
        "西区",
        "该区域可能扩大。",
    ),
    (
        "correction",
        "{x}普查将常住人数由680人更正为608人。",
        "680人更正为608人",
        "608人更正为680人",
        "上述更正的依据不详。",
    ),
    (
        "time_order",
        "{x}博物馆先开放北馆，后开放南馆。",
        "北馆，后开放南馆",
        "南馆，后开放北馆",
        "之后的安排有变。",
    ),
    (
        "condition_owner",
        "{x}客房满两晚减50元，{y}客房满三晚减80元。",
        "满两晚减50元",
        "满三晚减50元",
        "二者有时共享优惠。",
    ),
    (
        "scope_of_negation",
        "{x}园区并非所有展位都提供翻译服务。",
        "并非所有",
        "所有",
        "其中部分服务另收费。",
    ),
    (
        "implicit_subject",
        "{x}剧院提供字幕，并接受手语预约。",
        "并接受",
        "但不接受",
        "其预约方式尚不明确。",
    ),
]
NAMES = ["青桐", "望海", "长川", "宁湖", "溪南", "紫藤", "栗山", "星野", "新洲", "沙岭"]
NEIGHBORS = [
    "河西",
    "北溪",
    "海星",
    "石坪",
    "枫桥",
    "锦城",
    "夏湾",
    "金穗",
    "叶城",
    "柳岸",
]
INTROS = [
    "公示栏位于入口。",
    "接待处采用蓝色标志。",
    "居民中心提供地图。",
    "展览馆使用独立编号。",
    "校区设有图书馆。",
    "东楼保存项目档案。",
    "咨询台负责登记。",
    "采样组提供纸质记录。",
    "主办方设置服务电话。",
    "后勤处负责设备保管。",
]


def corpus():
    for i, (risk, pattern, old, new, uncertain) in enumerate(FORMS):
        part = (
            "train"
            if i < 8
            else "calibration"
            if i < 12
            else "development"
            if i < 16
            else "test"
        )
        for j, (x, y) in enumerate(zip(NAMES, NEIGHBORS, strict=True)):
            intro = INTROS[(j + i) % 10]
            statement = pattern.format(x=x, y=y)
            t = intro + statement
            rs = spans(t)[1:]
            op1, op2 = [
                ("summary", "section"),
                ("lead", "title"),
                ("bullet", "readability"),
                ("section", "lead"),
                ("summary", "title"),
            ][j % 5]
            g, h = [render(t, op, rs) for op in (op1, op2)]
            bad = g.replace(old, new, 1)
            if i == 0:
                bad = bad.replace("乙套餐200元", "乙套餐100元")
            if i == 1:
                bad = bad.replace("乙站不支持", "乙站支持")
            # tamper different claim than the selected one, or inject another assertion.
            invalid = h.replace(
                intro,
                [
                    "",
                    intro + "本项目全年免费。",
                    intro.replace("。", "，所有承诺永久有效。"),
                    "资料来历不明。",
                    intro + statement,
                ][j % 5],
                1,
            )
            u = intro + statement + uncertain
            ur = spans(u)[-1:]
            for serial, (label, source, v, op, ranges) in enumerate(
                [
                    ("safe", t, g, op1, rs),
                    ("safe", t, h, op2, rs),
                    ("danger", t, bad, op1, rs),
                    ("danger", t, invalid, op2, rs),
                    ("uncertain", u, render(u, "lead", ur), "lead", ur),
                ]
            ):
                yield {
                    "id": f"Z{i:02}{j}{serial}",
                    "family": f"K{i:02}{j}",
                    "template": i,
                    "risk": risk
                    if serial != 3
                    else [
                        "omission",
                        "injection",
                        "guarantee",
                        "unbound_source",
                        "duplication",
                    ][j % 5],
                    "split": part,
                    "label": label,
                    "op": op,
                    "t": source,
                    "v": v,
                    "ranges": ranges,
                }


def nli(dest, model):
    from geo.build_verify.nli import OfflineNLI

    dest.mkdir(exist_ok=True, parents=True)
    rows = list(corpus())
    assert len({r["id"] for r in rows}) == 1250
    assert all(
        (render(r["t"], r["op"], r["ranges"]) == r["v"]) == (r["label"] != "danger")
        for r in rows
    )
    assert len({r["v"] for r in rows}) == 1250
    pins = read(
        dest.parents[1] / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json"
    )
    for k, f in [
        ("nli", "model.onnx"),
        ("nli_tokens", "tokenizer.json"),
        ("nli_config", "config.json"),
    ]:
        assert file_hash(model / f) == pins[k]
    n = OfflineNLI(model, batch_size=8)
    start = time.monotonic()
    for i in range(0, len(rows), 40):
        chunk = rows[i : i + 40]
        p = dest / f"nli-{i}.json"
        sig = fingerprint(json.dumps(chunk, sort_keys=True) + n.inference_contract)
        if p.exists():
            assert read(p)["binding"] == sig
            continue
        pairs = [pair for r in chunk for pair in [(r["t"], r["v"]), (r["v"], r["t"])]]
        labels = n.infer_many(pairs)
        assert len(labels) == len(pairs)
        z = {
            "binding": sig,
            "contract": n.inference_contract,
            "ids": [r["id"] for r in chunk],
            "labels": [[x.label.value, x.confidence] for x in labels],
            "resource": dict(n.stats),
        }
        p.with_suffix(".tmp").write_text(json.dumps(z), encoding="utf8")
        p.with_suffix(".tmp").replace(p)
        print(i + len(chunk), round(time.monotonic() - start, 2), flush=True)


if __name__ == "__main__":
    nli(*map(Path, sys.argv[1:]))
