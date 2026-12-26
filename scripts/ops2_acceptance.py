"""Independent article-level operation probes. No model transport or external writes."""

import argparse
import json
from collections import Counter
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid5

from geo.build_strategy import (
    adapt_response,
    catalog,
    execute,
    fingerprint,
    model_request,
)
from geo.build_verify import verify
from geo.document_processing.ir import parse_document
from geo.infrastructure.llm.adapter import LLMResponse, Usage
from geo.verification.fact_gate import compare
from geo.verification.verification_policy import disposition

OPS = {i["operation_id"]: i for i in catalog()["operations"]}
PROJECT = UUID(int=2311)
EDIT = {"MOVE", "SUPPLEMENT", "DETERMINISTIC", "CONSTRAINED"}
TABLE = "| 场地 | 座位 |\n| --- | --- |\n| 南坪 | 16个 |\n| ↑ | 24个 |"
QUESTION = "南坪如何预约场地？"
INTRO = """## 入场准备

从河岸步道进入园区后，沿标有书页图案的路牌走到服务台。工作人员会介绍当天开放的活动室，也会说明自助登记和现场咨询的区别。来访者可先打开平面图，查看无障碍入口、饮水点及楼梯的位置，确认自己想去的区域。

## 预约场地流程

先在屏幕上选择活动内容，核对场地名称、日期和参与人数。受理后可以保存登记回执。参与者在开始前到场，与其他人员约定集合位置，签到时按说明操作。场地入口旁有一张提示卡，列出常用物品的位置和活动结束后的整理步骤。

## 服务设施

阅览区为独自阅读的来访者提供安静的座位，交流区适合围坐讨论。公共书架按照主题分区，工作人员会在书车旁收取归还的读物。咨询台有纸质地图片，电子版可以在自助终端查看。天气变化时请留意入口处发布的通知。"""
LONG = """## 团队到访

组织者可以先汇总阅读偏好，把希望讨论的书目写在清单里。到场后由一名成员与工作人员核对登记信息，其他成员等候引导。资料按照阅读进度分发，若有多余的副本，请在结束时交还。团队还可自备纸笔，把讨论重点整理为短文。

## 设备借用

场地配有投影设备与桌面支架。管理员会先检查连接线并演示基本操作，再将保管清单交给使用者。使用时可以通过控制面板切换显示输入，若画面没有变化，应先检查线缆松动情况。归还前请退出个人账号并清除临时文件。

## 变更登记

如遇行程变化，可在回执中查找原登记记录，并向咨询台说明新的安排。工作人员会对照场地占用情况查找合适的时段。收到确认后请把新的地点发给参与者。原记录与更新记录均可在登记页查看。

## 志愿服务

志愿者可以在阅读交流活动中担任引导员，帮助新成员寻找书架和交流区域。每次活动结束后，负责人会与参与者一起回顾当天的安排，并将书目与讨论纪要交给负责整理的成员。感兴趣的成员可在服务台留下反馈。

## 离场核对

请将座椅放回标识位置，带走自己的物品。借用的扩音器、连接线及文具应分别放进对应的收纳箱，并在交接表中确认。离场前工作人员会巡视场地并记录遗留物品。物品招领信息汇总在服务台的记录册里。"""


def specimen(key):
    """Synthetic library guide. Each target is an exact span, never a borrowed response."""
    code = key[3:]
    op = OPS[key]
    before = "# 访客指南"
    after = INTRO + "\n\n" + LONG
    subject = "南坪"
    value = "南坪提供阅览服务。"
    query = "南坪"
    target = "南坪书房开放预约。"
    extra = {}
    signals = {}
    if code == "01A":
        after += "\n\n结论：南坪书房可在服务台预约。"
    if code == "01B":
        target = "各位读者好！"
        after = "南坪书房开放预约。\n\n" + after
    if code in ("01C", "10A", "10B", "10C"):
        before = "# 南坪"
        target = {
            "01C": "开放预约。",
            "10A": "它支持现场登记。",
            "10B": "提供纸质回执。",
            "10C": "上述设备支持导出。",
        }[code]
        subject = value = "南坪" if code != "10C" else "导览机"
        before = "# " + subject
        query = subject
        signals["unique_entity"] = True
    if code in ("02A", "02B", "02C"):
        point = "南坪书房仅限登记读者入场。"
        after += "\n\n" + point
        extra["points"] = [point]
        if code == "02C":
            target = "摘要：请看下文。"
    if code == "02D":
        target = "摘要：南坪书房开放预约。"
        value = "2026年暑期"
    if code in ("03A", "03B", "03C", "12A", "12B", "12C"):
        query = QUESTION
        extra["subqueries"] = [
            {"query": q, "score": x}
            for q, x in [
                (QUESTION, 0.12),
                ("如何借用设备？", 0.62),
                ("去哪里登记？", 0.71),
            ]
        ]
        value = "南坪读者可在服务台预约场地。"
        if code == "03B":
            before += "\n\n" + after
            after = ""
        if code == "03C":
            target = f"问：{query}\n答：欢迎体验。"
    if code == "04A":
        target, value = "南坪16个，北苑24个。", "16个"
    if code in ("04B", "04C", "04D", "07A"):
        target = TABLE
        if code in ("04B", "07A"):
            subject = "座位"
            value = "个" if code == "04B" else "2026年"
        if code == "04C":
            target = target.replace("↑", "北苑")
            value = "南坪座位为16个，仅限白天，来源：导览册。"
    if code in ("05A", "05B"):
        value = "南坪是园区的公共阅览空间。"
        if code == "05B":
            target = "南坪像一片书海。"
    if code in ("05C", "09B", "15A", "15B", "15C", "15D", "15E"):
        subject, value = "OPAC", "公共联机检索目录"
        if code == "15A":
            subject, value = "找书机", "书目检索终端"
        if code == "15C":
            subject, value = "查书机", "书目检索终端"
        if code == "15D":
            subject = "OAPC"
        if code == "15E":
            subject, value = "自助借阅机", "图书流通设备"
        target = subject + "位于南坪入口。"
        signals["trademark"] = False
    if code == "06A":
        target, value = "南坪本月新增座位16。", "16个"
    if code == "06B":
        target, value = "南坪开放16个座位。", "仅限白天"
    if code == "06C":
        target, value = "南坪预约占比增长10%。", "由45%变为55%，相差10个百分点"
    if code == "07B":
        value = "2026-08"
    if code == "07C":
        target, value = "南坪今年开放预约。", "2026年"
    if code.startswith("08"):
        value = "导览册，园区服务组，2026年"
        if code == "08A":
            after += "\n\n" + value
    if code in ("09A", "09C", "09D"):
        value = "南坪书房" if code == "09A" else "交流区"
        if code == "09C":
            query = value
        if code != "09D":
            target = "## 南坪"
    if code == "09E":
        extra["term"] = "阅览"
        target = "南坪" + ("阅览" * 25) + "。"
    if code == "11A":
        target = "#### 南坪书房"
    if code in ("11B", "11C"):
        query = "设备借用"
        if code == "11B":
            target = "## 概览"
    if code in ("13B", "13D", "17A", "17B"):
        value = "南坪提供16个座位。"
        if code != "13B":
            target = "南坪提供12个座位。"
        if code == "17A":
            signals["conflict"] = "SUPERSEDED"
    if code == "13C":
        value = "南坪获评园区阅读示范点。"
    if code.startswith("14"):
        before += "\n\n导览图列出了各处入口。"
        value = "南坪团队预约仅限工作日。"
    if code.startswith("16"):
        signals = {
            "public_snapshot": True,
            "private": False,
            {
                "16A": "http_error",
                "16B": "robots_blocked",
                "16C": "render_gap",
                "16D": "missing_semantic_tags",
            }[code]: True,
        }
    if code == "17C":
        signals["conflict"] = "DISPUTED"
    if code == "18B":
        signals = {"high_traffic": True, "high_citation": True, "fact_clear": True}
    if code == "18C":
        signals = {
            "optimal_utility": -1,
            "mandatory_blocker": False,
            "reasons": ["NET_LOSS"],
        }
    text = "\n\n".join(x for x in [before, target, after] if x)
    payload = dict(
        tenant=str(PROJECT),
        text=text,
        version=fingerprint(text),
        target=target,
        start=len(before) + 2,
        query=query,
        frozen=[],
        completed=list(op["predecessors"]),
        signals=signals,
        **extra,
    )
    if op["fact_type"]:
        fact = {
            "subject": subject,
            "value": value,
            "fact_id": "fact-guide",
            "source_id": "导览册",
            "kind": op["fact_type"],
            "tenant": str(PROJECT),
            "version": payload["version"],
            "authorized": True,
            "active": True,
            "tier": "A",
            "redacted": True,
            "exclusive": True,
        }
        if code.startswith(("03", "12")):
            fact["question"] = QUESTION
        if code in ("04C", "06B"):
            fact["condition"] = "仅限白天"
        if code == "04C":
            fact["quote"] = value
        if code == "06C":
            fact.update(baseline=45, post=55)
        payload["facts"] = [fact]
        if code in ("04A", "12C"):
            payload["facts"].append(
                fact
                | {
                    "fact_id": "fact-east",
                    "subject": "北苑" if code == "04A" else subject,
                    "value": "24个" if code == "04A" else "南坪提供纸质预约单。",
                }
            )
    if op["route"] == "CONSTRAINED":
        req = model_request(
            key, payload, trace_id=uuid5(PROJECT, key), model="offline-fixture"
        )
        option = json.loads(req.messages[1].content)["option"]
        reply = LLMResponse(
            text=json.dumps(option, ensure_ascii=False),
            provider="fixture",
            model="offline-fixture",
            requested_model="offline-fixture",
            model_config_version="v1",
            prompt_template_version=req.prompt_template_version,
            usage=Usage(source="mock"),
            finish_reason="stop",
            latency_ms=0,
            trace_id=req.trace_id,
            is_mock=True,
        )
        payload.update(adapt_response(req, reply))
    return payload


def document(payload):
    from geo.document_processing.ir import PASTE_PARSER_VERSION

    t = payload["text"]
    doc = parse_document(
        t.encode(),
        "markdown",
        version_id=uuid5(PROJECT, payload["version"]),
        tenant_id=PROJECT,
        source_uri="offline://guide",
        parser_version=PASTE_PARSER_VERSION,
    )
    blocks = [
        x
        for x in doc.blocks
        if x.position_status == "EXACT" and x.source_start is not None
    ]
    x = payload["start"]
    y = x + len(payload["target"])
    hits = [b.block_type for b in blocks if b.source_start < y and b.source_end > x]
    assert (
        hits
        and doc.content_sha256 == payload["version"]
        and t[x:y] == payload["target"]
    )
    return {"blocks": len(doc.blocks), "targets": hits, "parser": doc.parser_version}


def negative(key, p):
    route = OPS[key]["route"]
    if route in EDIT:
        return p | {"query": "货轮保险费率"}, "无关查询"
    if key == "OP_02A":
        t = "# 简介\n\n开放阅览。"
        return p | {"text": t, "version": fingerprint(t)}, "短文无要点"
    if key in {"OP_12A", "OP_03A"}:
        return p | {"subqueries": [{"query": "借阅", "score": 1.1}]}, "子问分数越界"
    if route == "TECHNICAL":
        return p | {"signals": p["signals"] | {"private": True}}, "私有页面"
    if key == "OP_09E":
        return p | {"term": "青鸟"}, "正文无该术语"
    if key == "OP_12B":
        return p | {"query": "不相关条目"}, "子问不匹配"
    if key == "OP_13A":
        return p | {"facts": [p["facts"][0] | {"exclusive": False}]}, "非独家事实"
    if key == "OP_15D":
        return p | {"signals": {"trademark": True}}, "保护商标"
    if key in {"OP_17A", "OP_17C", "OP_18B", "OP_18C"}:
        return p | {"signals": {}}, "触发条件不成立"
    if route == "FACT_REVIEW":
        return p | {
            "facts": [p["facts"][0] | {"subject": "无关联企业"}]
        }, "主体不在文中"
    if key == "OP_14C":
        return p | {"target": "不存在的场景"}, "目标不匹配"
    return p | {"version": fingerprint("另一版本")}, "原文版本不匹配"


def inspect_positive(key, p, result):
    from geo.build_strategy.engine import rollback

    route = OPS[key]["route"]
    status = {
        "DIAGNOSIS": "DIAGNOSED",
        "KNOWLEDGE": "BOUND",
        "QUALITY": "DIAGNOSED",
        "FACT_REVIEW": "REVIEW_REQUIRED",
        "HUMAN": "REVIEW_REQUIRED",
        "TECHNICAL": "TICKET",
        "PRESERVE": "PRESERVED",
    }.get(route, "CANDIDATE")
    assert result["status"] == status and result["changed"] == (route in EDIT)
    old, new = p["text"], result["text"]
    meta = result["details"]
    assert (old != new) == result["changed"] and rollback(old, new, result) == old
    if route == "TECHNICAL":
        assert p["signals"][meta["issue"]] and meta["action"] and not meta["applied"]
    if route == "PRESERVE":
        assert meta["identity"] == fingerprint(old) and meta["diagnostics"][
            "characters"
        ] == len(old)
    if route == "FACT_REVIEW":
        assert meta["findings"] and meta["semantic_equivalence"] == "UNKNOWN"
    if route == "DIAGNOSIS":
        if key == "OP_02A":
            assert all(
                old[it["start"] : it["end"]] == it["text"] for it in meta["points"]
            )
        else:
            assert meta["gaps"][0]["query"] == QUESTION
    if route == "QUALITY":
        assert meta["flag"] and meta["count"] == old.count(p["term"])
    if route == "KNOWLEDGE":
        assert meta["fact_ids"] == ["fact-guide"]
    if route == "HUMAN":
        assert meta["reason"]
    if route == "CONSTRAINED":
        assert meta["source"] == "SYNTHETIC"
    if route == "DETERMINISTIC":
        expected = {
            "04A": "| 北苑 | 24个 |",
            "04B": "座位（个）",
            "04D": "| 南坪 | 24个 |",
            "05C": "OPAC（公共联机检索目录）",
            "06A": "新增座位16个。",
            "06C": "预约占比由45%变为55%，相差10个百分点。",
            "07A": "座位（2026年）",
            "07B": "截至2026-08，南坪",
            "07C": "南坪2026年开放",
            "08A": "（来源：导览册，园区服务组，2026年）",
            "08B": "（来源：导览册，园区服务组，2026年）",
            "09A": "## 南坪书房",
            "09B": "OPAC（公共联机检索目录）",
            "09C": "## 南坪 · 交流区",
            "09D": "南坪书房开放预约。 · 交流区",
            "10A": "南坪支持现场登记。",
            "10B": "南坪提供纸质回执。",
            "10C": "导览机支持导出。",
            "11A": "## 南坪书房",
            "15A": "找书机（书目检索终端）",
            "15B": "OPAC（公共联机检索目录）",
            "15C": "书目检索终端位于南坪入口。",
            "15E": "自助借阅机（图书流通设备）",
        }[key[3:]]
        assert expected in new and expected not in old.replace("#### 南坪书房", ""), key
    if route == "MOVE":
        assert sorted(new) == sorted(old)
    if route not in EDIT:
        return None
    patches = [
        {"start": a, "end": b, "before": old[a:b], "after": s}
        for a, b, s in meta["edits"]
    ]
    audit = verify(
        old,
        new,
        frozen=p["frozen"],
        patches=patches,
        source_sha256=p["version"],
        as_of=datetime(2026, 12, 25, tzinfo=UTC),
    )
    assert audit["patch_status"] == "MATCH" and not audit["publication_eligible"]
    findings = list(compare(old, new, key))
    return {
        "patch": audit["patch_status"],
        "wp13_clause": disposition(findings, "OFFLINE_RESEARCH"),
        "clause_codes": sorted({i.code for i in findings}),
        "independent": audit["status"],
        "independent_codes": sorted({i["code"] for i in audit["findings"]}),
    }


def check(key):
    from geo.build_strategy.engine import rollback

    p = specimen(key)
    doc = document(p)
    op = OPS[key]
    normal = execute(key, p)
    audit = inspect_positive(key, p, normal)
    cases = []

    def record(name, desc, inputs, expect):
        original = deepcopy(inputs)
        out = execute(key, inputs)
        assert out["status"] == expect, (key, name, out["reason"])
        assert inputs == original and out["publish"] == "HOLD_PUBLISH"
        if expect != "CANDIDATE":
            assert not out["changed"] and out["text"] == inputs["text"]
        cases.append(
            {"scenario": name, "description": desc, "input": inputs, "output": out}
        )
        return out

    record("正常", "结构化样稿与合成证据", p, normal["status"])
    alternate, why = negative(key, p)
    response = record(
        "不适用", why, alternate, "DIAGNOSED" if key == "OP_09E" else "BLOCKED"
    )
    if key == "OP_09E":
        assert not response["details"]["flag"]
    omit, desc = (
        ({"completed": []}, "未执行前置")
        if op["predecessors"]
        else ({"facts": []}, "缺少事实")
        if p.get("facts")
        else ({"tenant": ""}, "缺项目标识")
    )
    record("缺项", desc, p | omit, "BLOCKED")
    protected = record(
        "冻结",
        "全文冻结",
        p | {"frozen": [[0, len(p["text"])]]},
        "BLOCKED" if op["route"] in EDIT else normal["status"],
    )
    if op["route"] in EDIT:
        assert protected["reason"] == "FROZEN_RANGE"
    previous = op["conflicts"][:1] or ["OP_01A", "OP_18A"]
    conflict = record(
        "冲突",
        "冲突操作在先" if op["conflicts"] else "前序记录自身冲突",
        p | {"completed": p["completed"] + previous},
        "BLOCKED",
    )
    assert conflict["reason"] == "CONFLICT"
    again = record(
        "重复",
        "同一计划已完成本操作",
        p | {"completed": p["completed"] + [key]},
        "BLOCKED",
    )
    assert again["reason"] == "REPEATED_OR_UNKNOWN_ACTION"
    restored = rollback(p["text"], normal["text"], normal)
    cases.append(
        {
            "scenario": "回退",
            "description": "逆补丁" if normal["changed"] else "原样校验",
            "input": {
                "original": p["text"],
                "result": normal,
                "current": normal["text"],
            },
            "output": {
                "text": restored,
                "status": "RESTORED" if normal["changed"] else "UNCHANGED",
                "sha256": fingerprint(restored),
            },
        }
    )
    if op["fact_type"]:
        record(
            "撤权",
            "事实失效",
            p | {"facts": [f | {"active": False} for f in p["facts"]]},
            "BLOCKED",
        )
        record(
            "跨项目",
            "异项目资料",
            p | {"facts": [f | {"tenant": "other"} for f in p["facts"]]},
            "BLOCKED",
        )
    elif normal["changed"]:
        record(
            "撤权",
            "上游撤权信号",
            p | {"signals": p["signals"] | {"revoked": True}},
            "BLOCKED",
        )
    if op["route"] == "CONSTRAINED":
        record("模型不可用", "无合格响应", p | {"response": None}, "BLOCKED")
        record("输出不符", "要求以外的返回内容", p | {"response": "{}"}, "BLOCKED")
    return {
        "operation": key,
        "name": op["name"],
        "strategy": op["parent_strategy_id"],
        "route": op["route"],
        "executor_version": op["executor_version"],
        "article": doc,
        "audit": audit,
        "cases": cases,
    }


def receipts(hotfix):
    from geo.build_audit.__main__ import checked_drafts
    from geo.build_audit.ledger import manifest, reconcile

    n = manifest(hotfix)
    entries, replies = reconcile(hotfix)
    drafts, _ = checked_drafts(hotfix, entries, replies)
    raw = [r for r in entries if r["classification"] == "EDIT_JSON"]
    models = [k for k, v in OPS.items() if v["route"] == "CONSTRAINED"]
    result = []
    for key in models:
        req = model_request(
            key, specimen(key), trace_id=uuid5(PROJECT, key), model="offline-fixture"
        )
        rows = [r for r in raw if r["operation"] == key]
        assert not any(r["template"] == req.prompt_template_version for r in rows)
        result.append(
            {
                "operation": key,
                "same_operation": len(rows),
                "legacy_templates": sorted({r["template"] for r in rows}),
                "new_template": req.prompt_template_version,
                "template_matches": 0,
                "reused": 0,
                "legacy_pilot002_complete": sum(
                    key in d["operations"].split("|") for d in drafts
                ),
            }
        )
    return {
        "manifest": n,
        "reconstructed": len(drafts),
        "requests": len(entries),
        "legacy_edit_json": len(raw),
        "models": result,
        "external_calls": 0,
    }


def business(run):
    """Exercise the application's planner and verifier, with fixture-local grants only."""
    from geo.studio.flow import decide, simulate

    key = run["operation"]
    p = run["cases"][0]["input"]
    state = {
        "text": p["text"],
        "done": [],
        "edited": [],
        "frozen": [],
        "format": "markdown",
    }
    ctx = {
        "space": p["tenant"],
        "queries": [p["query"]],
        "strategies": [run["strategy"]],
        "algorithm": "ROLLING_H2",
        "facts": [f | {"quote": f["subject"] + f["value"]} for f in p.get("facts", [])],
        "paused": [],
        "article_id": p["version"],
        "execution_id": str(uuid5(PROJECT, key)),
        "budget": 1,
    }
    report, picks, _ = decide(state, ctx, 1, set())
    match = next((k for k, v in picks.items() if v["operation"] == key), None)
    info = {
        "recalled": bool(match),
        "first_choice": bool(match and match in report["operations"]),
        "other_operations": sorted({v["operation"] for v in picks.values()} - {key}),
    }
    if match:
        result = simulate(ctx | {"only": match}, state)
        rows = result["rounds"] + result["rejected"]
        assert (
            len(rows) == 1 and rows[0]["operation"] == key and not result["publication"]
        )
        assert rows[0]["text"] == run["cases"][0]["output"]["text"]
        info.update(
            verdict=rows[0]["verdict"],
            retained=result["text"] != p["text"],
            counts=result["counts"],
        )
    return info


def main():
    from geo.build_audit import DEFAULT

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--hotfix", type=Path, default=DEFAULT)
    parser.add_argument("--business", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    if any(
        args.out.resolve().is_relative_to(root.resolve())
        for root in (args.hotfix, args.hotfix.parent / "GEO-MODEL-002-R1")
    ):
        raise ValueError("Evidence is read-only")
    args.out.mkdir(exist_ok=True, parents=True)
    runs = [check(k) for k in OPS]
    assert len(runs) == 62
    if args.business:
        for run in runs:
            run["flow"] = business(run)
    report = {
        "operations": len(runs),
        "core": sum(len(r["cases"][:7]) for r in runs),
        "tests": sum(len(r["cases"]) for r in runs),
        "routes": Counter(r["route"] for r in runs),
        "changed": Counter(
            r["route"] for r in runs if r["cases"][0]["output"]["changed"]
        ),
        "wp13": Counter(r["audit"]["wp13_clause"] for r in runs if r["audit"]),
        "independent": Counter(r["audit"]["independent"] for r in runs if r["audit"]),
        "provider_calls": 0,
        "flow": Counter(
            r["flow"].get("verdict", "NOT_RECALLED") for r in runs if "flow" in r
        ),
    }
    for name, data in [
        ("evidence", runs),
        ("summary", report),
        ("history", receipts(args.hotfix)),
    ]:
        (args.out / (name + ".json")).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
