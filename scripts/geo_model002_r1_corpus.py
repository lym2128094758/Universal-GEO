"""Freeze the new article families and paired Pilot-002 query schedule."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from scripts.geo_model002_corpus import DATA, canonical

SEEDS = DATA / "geo_model002_r1_cases.json"
FREEZE = DATA / "geo_model002_r1_frozen.json"
FROZEN = "业务记录用于追溯已经签发的当期回执。遇到争议时须保留原始凭证。"
ARM_ORDER = "ADEBC"
SPLITS = ("fixed", "overlap", "structure")
BUDGETS = (120, 256, 512, 1024, 2048)
SUBJECTS = (
    (
        "受理单附页与以前版本混在同一个夹层",
        "将现行受理单放在回执袋首层，历史资料另外编号",
    ),
    ("工作环节的接洽人与前一班账户不一致", "联系当班人员核对身份再完成交接"),
    ("来件只印出到达时间，承办字段暂时留空", "先记录来处，等待负责窗口补写承办信息"),
    ("图样有早期批次的附加颜色标记", "原样留存标签照片，再把现行编号写到附页"),
    ("电子目录的名称比现场铭牌短", "核对实物编号并登记两个名称的对应关系"),
    ("接收者所在小组发生临时换班", "将未结束事项登记为待核对，并联系替班人员"),
    ("交付单上的数量需要第二人确认", "先保留双方记录，在控制页记入核对时间"),
    ("复核出的旧台账与新设备包不一致", "保存旧台账，由核查人标明对应检修或订单"),
    ("现场窗口接收了同一申请的多个副本", "按唯一回执号整理成一个待处理事项"),
    ("现场负责人需要临时借看既有记录", "在移交清单注明可能的归还位置"),
    ("有附图可以认出位置但没有材料编号", "请经办人补查原编号，附图先入待确认目录"),
    ("业务节选缺少结束日期或生效时间", "把原签发件与通知栏比对后登记时点"),
    ("页面示意在更换后仍流通用于培训", "在新版附件中保留变更记录与替代材料编号"),
    ("班组要求把异常处置转给其他窗口", "保留来件摘要和接洽人，转交原因另记"),
    ("两张表使用不同的栏目描述同一结果", "将栏目对应关系保存到审阅页，由双方确认"),
    ("现场资料夹放入了不相关的归档材料", "记录发现时间与原位置，再回到正确资料夹"),
    ("交付人报出未能在系统找到的旧编号", "核对历史登记人和办理时点，避免覆盖现行数据"),
    ("当班启用了新图例但旧通知尚未撤下", "在公告旁补充生效时段和替换记录归属"),
    ("操作结果已签收但反馈附件未送达", "交接事项保持完成，反馈单单独记为待收"),
    ("保存方式变化导致审批联暂时不可见", "按原目录检索审批凭证，找回后建立交叉索引"),
    ("当事人撤回尚未受理的旧申请", "记录撤回时点，下一个批次按新申请重新处理"),
    ("窗口拿到供阅览的未签名复印件", "另行查询原签发文件，用材料来源佐证"),
    (
        "工作清单把演练动作编排到日常事项中",
        "按活动来源区分演练记录，现场决定按既有规定",
    ),
    ("复查人员提出需要核验附带例外条款", "拉出关联通知和保留内容，交由原负责小组复核"),
)
DOMAIN_CASE = {
    "edu": ("教学室", "教务员", "报名组", "课程样册"),
    "ce": ("试用台", "演示员", "型号架", "配套清册"),
    "ind": ("试验台", "班组长", "检具库", "测点档案"),
    "sw": ("演练区", "系统管理员", "实施组", "上线清单"),
    "svc": ("签收处", "值班员", "服务区", "交接册"),
    "tour": ("入口处", "导览员", "集合点", "游线图"),
}
CHALLENGES = {
    "edu": ("问答缺口", "适用边界"),
    "ce": ("多型号对比", "指代不清"),
    "ind": ("数值与工况分离", "正文与表格冲突"),
    "sw": ("术语冲突", "标题层级混乱"),
    "svc": ("低质量重复摘要", "缺少授权事实"),
    "tour": ("时间有效性", "来源与事实分离"),
}


def documentary_ledger(prefix, owner, labels, length):
    site, role, zone, book = DOMAIN_CASE[prefix]
    for page, point in enumerate(range(0, length, 12), 1):
        rows = [
            f"## {book}第{page}辑",
            f"{role}在{site}核对本辑归属。涉及{zone}的纸质记录，签发人另附日期和交接编号。",
            "|登记码|核查对象及事项|核验后的处理|对应归档路径|",
            "|---|---|---|---|",
        ]
        for i in range(point, min(point + 12, length)):
            label = labels[(i * 3 + page) % len(labels)]
            problem, next_step = SUBJECTS[(i + page * 7) % len(SUBJECTS)]
            rows.append(
                f"|{owner}-{i + 201}|{label}受理时，{problem}。|{next_step}。|"
                f"{site}受理，{role}核对，副联进入{zone}的{book}分册。|"
            )
        yield "\n".join(rows)


def support_facts(case_id, owner, product, query, ordinal):
    if ordinal == 2:
        return [
            {
                "attribute": "boundary_spec",
                "value": "现场登记窗口",
                "claim": f"{owner}{product}仅在当期公布的现场登记窗口受理补办。",
            },
        ]
    if ordinal == 3:
        return [
            {
                "attribute": "verified_qa_fact",
                "value": {"question": query},
                "claim": f"{owner}{product}的补办申请需出示当期回执编号。",
            },
            {
                "attribute": "tier_AB_unique_fact",
                "value": 2,
                "unit": "份",
                "claim": f"{owner}{product}的补办登记需要2份原始申请联。",
            },
        ]
    if ordinal == 4:
        return [
            {
                "attribute": "terminology_glossary",
                "value": {"term": "业务回执", "alias": "办结联"},
                "claim": f"{owner}{product}现行操作词表把办结联统一登记为业务回执。",
            },
        ]
    if case_id in {"ce-05", "tour-05"}:
        return [
            {
                "attribute": "boundary_spec",
                "value": "其他受理点",
                "claim": f"{owner}{product}的直营受理单无法在临时受理点修改。",
            },
        ]
    return []


def cases():
    for data in json.loads(SEEDS.read_bytes()):
        code, industry, owner, product, title, intro, first, second, third, labels = (
            data
        )
        prefix, suffix = code.split("-")
        ordinal = int(suffix)
        family = f"r1-{code}"
        labels = labels.split(",")
        partition = (
            "development"
            if ordinal <= 2
            else "challenge"
            if ordinal <= 4
            else "natural_holdout"
        )
        questions = [
            {
                "id": "q1",
                "intent": "information",
                "query": f"{owner}{product}的主要使用条件和服务范围是什么？",
                "required": [first + "。", second + "。"],
            },
            {
                "id": "q2",
                "intent": "howto",
                "query": f"办理{owner}{product}时，遇到例外或需要补办怎样处理？",
                "required": [third + "。"],
            },
        ]
        facts = support_facts(code, owner, product, questions[1]["query"], ordinal)
        if ordinal == 3:
            questions[1]["required"].append(facts[0]["claim"])
        site, role, zone, book = DOMAIN_CASE[prefix]
        lead = (
            f"{intro}。{role}在{site}把现场办理次序和资料签字要求写进{book}。"
            f"关于{labels[0]}与{labels[1]}，工作人员分开做登记。"
            "面向初次办理的人员，现场通知栏按先后顺序提供信息。后续核对从原回执反查当期公告。"
        )
        paragraph2 = (
            f"{zone}使用单独的领取顺序。{labels[2]}的指引声称可以帮助区分不同类型的办理记录。"
            f"看到与本期无关的材料时，可把签发方和日期记在另页。{labels[3]}由当班{role}回收。"
            "需要查找旧班次公告时，在入口目录按事项简称和来件时点定位材料。"
        )
        title_body = f"{title}" if ordinal in {3, 4, 6} else f"{owner}{product} {title}"
        if ordinal == 4:
            parts = [
                f"# {title_body}",
                lead,
                "#### 资料",
                "它需要先核对现场材料，随后将本期签章记录写进档案。",
                "##### 说明",
                "其当日办理内容依现场联络结果顺序登记。",
                "### 概览",
                "该服务沿用业务回执，也有值班员在登记单写成办结联。",
                f"业务回执请提交{zone}。",
            ]
        else:
            parts = [
                f"# {title_body}",
                lead,
                f"## {labels[0]}与{labels[1]}",
                paragraph2,
            ]
        if ordinal in (1, 4, 5):
            parts += ["## 末页规则", f"结论：{first}。", second + "。"]
        else:
            parts += ["## 办理规则", first + "。", f"## {labels[4]}", second + "。"]
        if ordinal == 6:
            parts[1] = f"要点：{first}。{second}。" + lead
        if code in {"ind-03", "ce-03"}:
            parts += [
                (
                    "|登记项|历史说明|现行查询口径|\n|---|---|---|\n"
                    f"|{product}|旧文件列出的观察时段为16小时|现行应从签发的规则识别适用工况|"
                )
            ]
        parts += [third + "。", "## 核对凭证", FROZEN]
        # Extended families have realistic appendices with independently keyed
        # records. The source of evidence still lies in the frozen case wording.
        if code in {"ind-01", "sw-05"}:
            parts += list(documentary_ledger(prefix, owner, labels, 148))
        elif code in {"tour-05", "ce-03", "svc-04", "edu-04"}:
            parts += list(documentary_ledger(prefix, owner, labels, 58))
        elif ordinal in {2, 5}:
            parts += list(documentary_ledger(prefix, owner, labels, 22))
        original = "\n\n".join(parts)
        yield {
            "id": family,
            "family": family,
            "industry": industry,
            "partition": partition,
            "article_type": "公开服务指引或操作说明",
            "title": f"{owner}{product} {title}",
            "owner": owner,
            "product": product,
            "source": original,
            "frozen": [FROZEN],
            "facts": facts,
            "questions": questions,
            "challenge_scope": CHALLENGES[prefix] if partition == "challenge" else [],
            "fact_inventory": [first + "。", second + "。", third + "。"],
        }


def manifest():
    roster = {}
    for case in cases():
        roster[case["id"]] = {
            "article_sha256": sha256(case["source"].encode()).hexdigest(),
            "case_sha256": sha256(canonical(case)).hexdigest(),
            "family_partition": case["partition"],
            "han": sum("\u4e00" <= char <= "\u9fff" for char in case["source"]),
            "queries": [item["id"] for item in case["questions"]],
        }
    return {
        "protocol": "Pilot-002/2026-12/R1",
        "primary": {
            "metric": "independent_supported_required_evidence_all",
            "arm_artifact": "delivered",
            "partition": "natural_holdout",
            "split": "structure",
            "ranker": "rrf",
            "tokens": 256,
        },
        "secondary": [
            "raw_generation_safety",
            "lexical_support",
            "semantic_evidence_grade",
            "necessary_fact_coverage",
            "unique_evidence_recall",
            "MRR",
            "NDCG",
            "review_rate",
            "blocked_rate",
            "elapsed_and_cost",
            "edit_distance",
        ],
        "splits": list(SPLITS),
        "budgets": list(BUDGETS),
        "pairs": ["D-A", "D-B", "D-C", "E-D", "E-C"],
        "families": roster,
    }


def checked_cases():
    if FREEZE.read_text(encoding="utf8").encode() != canonical(manifest()):
        raise ValueError("Pilot-002 preregistration differs from source.")
    return list(cases())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--preregister", action="store_true")
    args = parser.parse_args()
    if args.preregister:
        freeze = canonical(manifest())
        with FREEZE.open("xb") as destination:
            destination.write(freeze)
    args.output.mkdir(parents=True, exist_ok=True)
    for case in checked_cases():
        root = args.output / case["id"]
        root.mkdir(exist_ok=True)
        (root / "source.md").write_text(case["source"], encoding="utf8", newline="\n")
        (root / "case.json").write_bytes(canonical(case))
    (args.output / "preregistration.json").write_bytes(canonical(manifest()))


if __name__ == "__main__":
    main()
