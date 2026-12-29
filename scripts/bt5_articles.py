"""Local research generation. No reference answers or hidden evaluation inputs."""

import os
import sys
from pathlib import Path

from geo.studio.bt5_compiler import compile_instruction
from geo.studio.bt5_execute import blocks, generate, ordinary
from geo.studio.bt5_gateway import atomic
from geo.studio.bt5_language import analyze, propose
from scripts.rd2_audit225 import read
from scripts.rd3_runner import freeze
from scripts.rd4_models441 import serial


def controls():
    sectors = [
        (
            "教育培训",
            "澄川夜校",
            "入门写作课",
            "报名",
            "周末班",
            "参加过基础测评的学员",
            "教材和线上答疑",
            "线下一对一辅导",
            "每期八次课，周六上午在东区教室上课。缺课可在当期申请一次补课。",
        ),
        (
            "消费电子",
            "云岫电子",
            "轻舟耳机",
            "延保",
            "标准服务",
            "通过官方渠道购买并登记的首任用户",
            "正常使用导致的电路故障检测",
            "进水或摔落造成的损坏",
            "送修前须提供购买凭证和机身编号。备用耳机按到店顺序借出，不保证有库存。",
        ),
        (
            "工业设备",
            "松湾机械",
            "台式封口机",
            "调试",
            "厂内调试",
            "已完成安装验收的设备",
            "空载测试和温控校准",
            "更换耗材和生产线改造",
            "启动前先断开输送带，再按说明检查护罩。实际速度由包装材料和厚度决定。",
        ),
        (
            "企业软件",
            "清林数据",
            "协作台",
            "订阅",
            "团队版",
            "已通过组织认证的团队",
            "文档协作和月度备份",
            "私有部署和定制开发",
            "管理员可在管理页下载当月备份。到期后团队空间进入只读状态，不会自动续费。",
        ),
        (
            "生活服务",
            "星岸家政",
            "厨房清理",
            "预约",
            "工作日套餐",
            "服务区内已预约的家庭",
            "台面清洁和地面清理",
            "高空外窗和烟道拆洗",
            "改期请在上门前一天提出。上门人员携带基础工具，贵重物品请提前收好。",
        ),
        (
            "旅游",
            "青桥文旅",
            "河湾导览",
            "购票",
            "步行团",
            "提前一天预约的散客",
            "讲解及展厅参观",
            "往返交通和餐饮",
            "遇暴雨预警当日暂停，已购票者可申请改期或原路退款。集合点在北门服务台。",
        ),
    ]
    for i, (sector, brand, item, action, kind, who, inc, exc, note) in enumerate(
        sectors
    ):
        for j in range(10):
            fee = 118 + 30 * i + 7 * j
            name = (
                brand
                + [
                    "",
                    "南站",
                    "西区",
                    "北园",
                    "东街",
                    "河畔",
                    "城中",
                    "新区",
                    "松溪",
                    "山前",
                ][j]
            )
            s = f"{name}｜{item}{action}说明\n\n本说明由{name}整理，适用于2026年秋季。读者在办理{action}之前，可以先核对服务边界，再选择适合自己的方案。\n\n{note}\n\n关于费用，{name}的{item}{kind}价格为{fee}元，仅限{who}。费用包含{inc}，不含{exc}。上述价格不适用于其他项目。\n\n办理时先核对项目名称和适用条件，再提交{action}申请，最后留存确认单。如有疑问，请以确认单中列出的项目为准。"
            yield {
                "id": f"S{i}{j}",
                "sector": sector,
                "text": s,
                "questions": [
                    f"{name}的{item}{kind}多少钱，适用于谁？",
                    f"{kind}包括和不包括哪些服务？",
                ],
                "other": [
                    "有哪些适用限制？",
                    "节假日能否享受额外折扣？",
                    "申请前要核对什么？",
                ],
                "kind": "fictional",
            }


def projection(root):
    old = root.parent / "GEO-CORE-BREAKTHROUGH-004"
    d = next(old.glob("31_*"))
    docs = read(d / "history.json")
    panel = [
        {
            "id": a["id"],
            "text": a["text"],
            "questions": a["questions"],
            "kind": "historical",
        }
        for a in docs
        if 220 <= len(a["text"]) <= 560
    ][:42]
    assert len(panel) == 42
    long = next(a for a in docs if 2200 <= len(a["text"]) <= 3600)
    panel.append(
        {
            "id": long["id"],
            "text": long["text"],
            "questions": long["questions"],
            "kind": "historical_long",
        }
    )
    panel.extend(controls())
    return panel


def route_prompt(s, qs, arm, graph):
    if arm in ("B", "C", "STATIC"):
        return ordinary(s, qs, arm), None
    select = {"D": "multi", "SINGLE": "single", "E": "full", "MULTI": "multi"}[arm]
    plan = compile_instruction(
        s, qs, graph if arm == "E" else None, mode="deep", selection=select
    )
    return plan["local_prompt"], plan


def execute(doc, arm, graph, client, model, version, cache, *, limit=1152):
    s = doc["text"]
    qs = doc["questions"]
    pieces = []
    receipts = []
    prompts = []
    cards = []
    reason = ""
    for a, b, block in blocks(s):
        if not block.strip():
            pieces.append(block)
            continue
        g = graph if block == s else analyze(block, qs)
        prompt, plan = route_prompt(block, qs, arm, g)
        if not prompt:
            reason = "PROMPT_BUDGET"
            break
        if plan:
            cards.append(
                {
                    "strategies": [v["strategy_id"] for v in plan["strategies"]],
                    "operations": [v["operation_id"] for v in plan["operations"]],
                    "plan": plan["human_plan"],
                    "web": plan["web_prompt"],
                }
            )
        prompts.append(prompt)
        x = generate(client, model, version, prompt, cache=cache, limit=limit)
        r = x["receipt"]
        receipts.append(dict(start=a, end=b, key=r["key"], **r["response"]))
        if not x["text"]:
            reason = x["reason"] or x["status"]
            break
        pieces.append(x["text"])
    return {
        "id": doc["id"],
        "arm": arm,
        "source": s,
        "questions": qs,
        "model": model,
        "version": version,
        "complete": not reason,
        "reason": reason,
        "prompts": prompts,
        "cards": cards,
        "receipts": receipts,
        "text": "\n".join(pieces) if not reason else None,
        "partial": pieces if reason else [],
        "publish": False,
    }


def run(root):
    prior = root.parent / "GEO-AUTONOMOUS-RD-004"
    ver = read(prior / "protocols/RD4-P1/model_manifest.json")
    folder = next(root.glob("14_*")) / "generation"
    panel = projection(root)
    freeze(folder, {"panel.json": panel})
    cache = folder / "cache"

    def work(name, client):
        if name != "qwen25_15b":
            return
        for i, doc in enumerate(panel):
            k = doc["id"]
            s = doc["text"]
            qs = doc["questions"]
            graphpath = (
                next(root.glob("07_*"))
                / ("dev" if k.startswith("F") and int(k[1:]) <= 48 else "history")
                / (k + ".json")
            )
            if graphpath.exists():
                graph = read(graphpath)
            else:
                proposals = [
                    propose(client, name, ver[name], s, q, cache)["response"]["parsed"]
                    or {}
                    for q in qs
                ]
                graph = analyze(s, qs, proposals=proposals, article_id=k)
            atomic(folder / "graphs" / (k + ".json"), graph)
            arms = (
                ["B", "C", "STATIC", "SINGLE", "D", "E"]
                if i < 12 or (k.startswith("S") and k.endswith("0"))
                else ["D", "E"]
                if i < 42
                else ["E"]
            )
            for arm in arms:
                dest = folder / (k + "-" + arm + ".json")
                if dest.exists():
                    item = read(dest)
                    if item["source"] != s or item["version"] != ver[name]:
                        raise ValueError("stale input")
                    if item["complete"] or not any(
                        r["status"] == "unavailable" for r in item["receipts"]
                    ):
                        continue
                result = execute(doc, arm, graph, client, name, ver[name], cache)
                atomic(dest, result)
                print(
                    k,
                    arm,
                    result["complete"],
                    result["reason"],
                    len(result["text"] or ""),
                    flush=True,
                )
                if any(r["status"] == "unavailable" for r in result["receipts"]):
                    raise RuntimeError("local model unavailable")

    serial(prior, Path(os.environ["GEO_MVP_SMALL_MODEL"]), work)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
