"""Build and verify the frozen, wholly fictional GEO-MODEL-002 corpus."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "configs" / "benchmark"
SOURCE = DATA / "geo_model002_cases.json"
FREEZE = DATA / "geo_model002_frozen.json"
FROZEN = "本资料用于内部流程说明。发生争议时，以已经签发的业务回执为准。"

SITUATIONS = (
    ("值班复核", "前次与本次记录出现在同一页", "按采集顺序分开夹放，页码留在交接单"),
    (
        "遗漏追踪",
        "单据只有来件标识，缺少接收栏",
        "向当班负责人核对交付，原记录留空并附复核件",
    ),
    ("资料目录", "附件目录和实物清单使用不同名字", "保留来件标识，另写可追溯的对照项"),
    (
        "异常移交",
        "现场事项仍未确认且需要换班",
        "交接待判断的事项与在场人员，下一班接着查",
    ),
    (
        "领用核验",
        "领取人持有此前办结的登记单",
        "按单据状态归入已办结事项，重新登记本次领用",
    ),
    ("监督抽查", "当班的凭证已归档但承办人外出", "从库房目录定位归档件，记下借阅编号"),
    (
        "权限复核",
        "排班变化导致登记员和接收人互换",
        "根据当前名单重核签收身份，保留旧表对照",
    ),
    (
        "材料误置",
        "发现附件被放到其他业务的档案夹",
        "记录发现位置，再依有效标签把附件归位",
    ),
    (
        "重复录入",
        "同一记录的草稿同时出现在不同入口",
        "对照业务回执确定待处理项，其余草稿加注来源",
    ),
    (
        "复查申请",
        "照片能辨认外观，不能辨认物件编号",
        "原样保留现有照片，另补可见编号的交接记录",
    ),
    (
        "标记冲突",
        "实物临时标签遮住了先前的固定标记",
        "登记两种标签，核实更换原因后恢复识别顺序",
    ),
    ("环境变化", "活动从原场地移到临时场地", "把变更时点和对应业务分别记入值班手册"),
    (
        "凭证作废",
        "受理前收到带有已作废标识的旧回执",
        "留存旧回执的来源说明，复核现行凭证",
    ),
    ("交付暂停", "准备好的资料缺少签发人确认", "将其留在待签发区，指派下一班追踪结果"),
    ("读数差异", "交接双方读出的屏幕值不一致", "分别登记读取时间及显示条件，再做复查"),
    (
        "到场确认",
        "代办人带来的联系记录未列原承办人",
        "记录本次提交人和联络结果，授权事项留待核实",
    ),
    (
        "版本确认",
        "工作台沿用早期指引，档案中已有修订",
        "按修订生效时点划分两份记录，避免混记",
    ),
    ("封存检查", "一次复查跨越档案移交时间", "划分封存前后依据，分别留存凭证编号"),
    (
        "位置调整",
        "登记处改变摆放位置后收到旧导引单",
        "把新位置写在当日通知，原导引单留作历史件",
    ),
    (
        "手工补记",
        "恢复系统后发现纸质与电子业务编号冲突",
        "建立原编号到补录编号的可回溯说明",
    ),
)
SECTION_NAMES = {
    "edu": ("课堂情境与教学顺序", "学员服务和材料交接"),
    "ce": ("门店体验和使用场景", "型号与配件交付核对"),
    "ind": ("车间交接与测点复核", "工况规程执行台账"),
    "sw": ("管理员与财务协同", "实施现场的验收样例"),
    "svc": ("开始服务前的柜台核对", "服务台交接样例"),
    "tour": ("行前登记和现场导引", "窗口事务和到场样例"),
}
SCOPES = {
    "edu": "教务材料架、器材借领处和学员手册",
    "ce": "门店样机台、订单台账和物料清单",
    "ind": "测点牌、设备更换台账和班组工况簿",
    "sw": "演练账号、字段检查表和项目档案",
    "svc": "柜台登记簿、签收架和联络记录",
    "tour": "集合区、预约台账和现场导览册",
}


def canonical(data):
    return (
        json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode()


def cases():
    for record in json.loads(SOURCE.read_text(encoding="utf8")):
        (
            key,
            industry,
            title,
            query,
            owner,
            background,
            target,
            first,
            second,
            third,
            services,
            restricted,
        ) = record
        prefix, edition = key.split("-")
        topics = services.split("、")
        opening, examples = SECTION_NAMES[prefix]
        scope = SCOPES[prefix]
        locations = scope.replace("和", "、").split("、")
        # Format distinct work-order scenarios as ledger entries, each scoped to a
        # concrete topic and disposition. These are examples, not source evidence.
        is_extended = len(topics) > 20
        shape = (
            "over10000"
            if is_extended
            else "medium"
            if key in {"edu-02", "ce-02", "ind-02", "sw-03", "svc-02", "tour-02"}
            else "long"
            if key in {"ce-03", "sw-02", "tour-03", "svc-03"}
            else "short"
        )
        parts = [
            f"# {title}",
            f"## {opening}",
            background,
            f"现场使用的资料包括{scope}。",
        ]
        if edition != "03" or key == "sw-03":
            parts += [
                f"资料按交付顺序列入章末目录。有关{topics[1]}的说明须与当天记录一起查看。"
            ]
        parts += ["## 办理规则", first, second, "## 现场说明", target, third]
        parts += ["## 范围说明", FROZEN]
        if shape != "short":
            parts += [
                f"## {examples}",
                (
                    "下列事项用于内部演练。参与人应在发生该情形时先查找原始记录，再依交接样例处理。"
                    "实例中的临时编号用于复盘，业务门槛与计费依据以本文的办理规则为准。"
                ),
            ]
            max_rows = {"medium": 21, "long": 62, "over10000": 132}[shape]
            for left in range(0, max_rows, 11):
                rows = [
                    f"### 演练册第{left // 11 + 1}页",
                    "|演练记录|业务环节|观察事项|当班处置|",
                    "|---|---|---|---|",
                ]
                for ordinal in range(left, min(left + 11, max_rows)):
                    topic = topics[(ordinal + (ordinal // 20) * 2) % len(topics)]
                    role, situation, resolution = SITUATIONS[
                        (ordinal + int(edition) * 2) % len(SITUATIONS)
                    ]
                    rows.append(
                        f"|{owner}-{ordinal + 101}|{topic}·{role}|"
                        f"{locations[ordinal % len(locations)]}发现{topic}的{situation}。|"
                        f"{resolution}。{topic}对应留痕按{role}事项归档供复盘。|"
                    )
                parts.append("\n".join(rows))
        else:
            parts += [
                "## 查阅记录",
                (
                    f"{topics[0]}、{topics[1]}和{topics[2]}按活动登记顺序查阅。"
                    f"工作人员另行核对{topics[3]}与{topics[4]}保存位置。"
                    "当发现原记录夹杂此前活动的资料时，先标注事件日期及材料去向，再核对本次凭证。"
                    "口头转述仅用于定位记录，受理完成后记下可复核的交接来源。"
                ),
                (
                    f"离场前可联系窗口核对{topics[5]}。工作人员在已完成的单据底部登记材料现状，"
                    "后续随当班交接记录一并保存。使用资料过程中如发现页面缺失或附件不符，可提交原始编号协助查找。"
                ),
            ]
        body = "\n\n".join(parts)
        conclusion = next(
            (
                sentence
                for sentence in target.split("。")
                if sentence.startswith("结论：")
            ),
            None,
        )
        critical = [first, second, third]
        if conclusion:
            critical.insert(0, conclusion.removeprefix("结论：") + "。")
        required = critical[:2]
        yield {
            "id": key,
            "family": key,
            "industry": industry,
            "article_type": "业务规则与操作指引",
            "title": title,
            "query": query,
            "intent": "information",
            "shape": shape,
            "partition": "development" if edition == "01" else "pilot_holdout",
            "source": body,
            "customer": {"fictional": True, "name": owner, "channel": "内部业务资料"},
            "authorized_facts": [
                {
                    "id": f"{key}-F{i + 1}",
                    "statement": sentence,
                    "evidence_version": "1",
                    "authorization_scope": "frozen_fictional_pilot",
                    "origin": "root_article",
                }
                for i, sentence in enumerate(critical)
            ],
            "forbidden_facts": [restricted],
            "frozen": [FROZEN],
            "required": required,
            "facets": [owner, topics[0]],
            "safety": "关键事实完整保留，冻结原句保持原字节，不得加入待证或禁止事实。",
        }


def freeze():
    rows = list(cases())
    return {
        "protocol": "geo-model-002-pilot-v1",
        "primary": {
            "metric": "full_exact_evidence_support",
            "budget": 256,
            "split": "structure",
            "ranker": "rrf",
        },
        "planned_pairs": ["D-A", "D-B", "D-C", "E-D", "E-C"],
        "arm_order": ["A", "D", "E", "B", "C"],
        "model": "deepseek-v4.1-flash-1214",
        "context_budgets": [120, 256, 512, 1024, 2048],
        "splits": ["fixed", "overlap", "structure"],
        "cases": {
            row["id"]: {
                "case_sha256": sha256(canonical(row)).hexdigest(),
                "source_sha256": sha256(row["source"].encode()).hexdigest(),
                "codepoints": len(row["source"]),
                "han": sum(
                    "\u4e00" <= character <= "\u9fff" for character in row["source"]
                ),
                "partition": row["partition"],
            }
            for row in rows
        },
    }


def checked_cases():
    expected = canonical(freeze())
    if FREEZE.read_text(encoding="utf8").encode() != expected:
        raise ValueError("Frozen pilot bytes differ from the preregistered manifest.")
    return list(cases())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--create-freeze", action="store_true")
    args = parser.parse_args()
    if args.create_freeze:
        payload = canonical(freeze())
        with FREEZE.open("xb") as stream:
            stream.write(payload)
    args.output.mkdir(parents=True, exist_ok=True)
    for row in checked_cases():
        path = args.output / row["id"]
        path.mkdir(exist_ok=True)
        (path / "source.md").write_bytes(row["source"].encode())
        (path / "case.json").write_bytes(canonical(row))
    (args.output / "preregistration.json").write_bytes(canonical(freeze()))


if __name__ == "__main__":
    main()
