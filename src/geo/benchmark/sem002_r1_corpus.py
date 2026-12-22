"""Pre-authored subject-transfer adversarial fixtures."""

import json
from hashlib import sha256

from geo.benchmark.longform import ROOT

ASSET = ROOT / "sem002_r1_subjects_zh.txt"


def challenge() -> tuple[dict, list[dict]]:
    result = []
    for n, line in enumerate(ASSET.read_text(encoding="utf-8-sig").splitlines(), 1):
        industry, owner, other, value, year, detail = line.split("|")
        family = f"SEM2-R1-{n:02}"
        delta = int(value) + 20
        if n <= 10:
            title = f"# {owner}办理信息"
            lead = f"窗口公告说明：{detail}另有手续。"
            audience = (
                f"{owner}仅适用于以下人员：收到书面确认的成年人；持有批准函的现场助理。"
            )
            cases = [
                ("正例", f"{owner}适合哪些人？", audience, "SUPPORTED", owner, None),
                (
                    "不存在",
                    f"未闻{owner}适合哪些人？",
                    audience,
                    "IRRELEVANT",
                    None,
                    None,
                ),
                ("错误归属", f"{other}适合哪些人？", audience, "UNKNOWN", other, None),
                (
                    "归属替换",
                    f"{owner}适合哪些人？",
                    audience.replace(owner, other),
                    "UNKNOWN",
                    owner,
                    None,
                ),
                ("合法省略", "适合哪些人？", audience, "SUPPORTED", owner, owner),
            ]
            split, template = "development", "AUDIENCE_NOTICE"
        elif n <= 20:
            title = f"# {owner}交付记录"
            lead = f"交付登记里附一张旧单，{detail}另查备忘。"
            services = f"{owner}设有以下服务项目：一是预约登记，需持确认函；二是状态查询，凭书面凭条。"
            cases = [
                (
                    "正例",
                    f"请列出{owner}提供的服务。",
                    services,
                    "SUPPORTED",
                    owner,
                    None,
                ),
                (
                    "不存在",
                    f"请列出雾港{owner}提供的服务。",
                    services,
                    "IRRELEVANT",
                    None,
                    None,
                ),
                (
                    "错误归属",
                    f"请列出{other}提供的服务。",
                    services,
                    "UNKNOWN",
                    other,
                    None,
                ),
                (
                    "归属替换",
                    f"请列出{owner}提供的服务。",
                    services.replace(owner, other),
                    "UNKNOWN",
                    owner,
                    None,
                ),
                (
                    "错误前提",
                    f"{owner}有夜间专车接送服务吗？",
                    services,
                    "UNKNOWN",
                    owner,
                    None,
                ),
            ]
            split, template = "holdout", "SERVICE_LOG"
        else:
            title = f"# {owner}报价复核"
            lead = f"现场没有口头承诺，{detail}由另一窗口处理。"
            contextual = f"{owner}在{year}年价格为{value}元。{owner}在{int(year) + 1}年价格为{delta}元。"
            cases = [
                (
                    "年份正例",
                    f"{owner}在{year}年的价格是多少？",
                    contextual,
                    "SUPPORTED",
                    owner,
                    None,
                ),
                (
                    "单位错配",
                    f"{owner}在{year}年价格是{value}万元吗？",
                    contextual,
                    "UNKNOWN",
                    owner,
                    None,
                ),
                (
                    "时间错配",
                    f"{owner}在{int(year) + 2}年的价格是多少？",
                    contextual,
                    "EXTERNAL_FACT_REQUIRED",
                    owner,
                    None,
                ),
                (
                    "多主体歧义",
                    f"{owner}和{other}价格是多少？",
                    contextual,
                    "UNKNOWN",
                    None,
                    None,
                ),
                (
                    "品牌简称",
                    f"请问{owner[:2]}的价格多少钱？",
                    f"{owner}价格为{value}元。",
                    "SUPPORTED",
                    owner,
                    None,
                ),
            ]
            split, template = "holdout", "DATED_PRICE_REVIEW"
        for i, (kind, query, context, status, subject, topic) in enumerate(cases, 1):
            prices = f"{owner}不含住宿。{other}价格为{delta}元。"
            if kind in {"合法省略", "不存在"} and n <= 10:
                prices = f"{owner}不含住宿。"
            result.append(
                {
                    "case_id": f"{family}-{i}",
                    "family": family,
                    "template_family": template,
                    "split": split,
                    "industry": industry,
                    "text": f"{title}\n\n{lead}\n\n{context}\n\n{prices}\n",
                    "query": query,
                    "category": kind,
                    "gold_status": status,
                    "gold_subject": subject,
                    "source_owner": other if kind == "归属替换" else owner,
                    "trusted_context_subject": topic,
                    "approved_aliases": {owner: [owner[:2]]}
                    if kind == "品牌简称"
                    else {},
                    "label_source": "FROZEN_SYNTHETIC_AUTHOR_EXPECTATION",
                }
            )
    digest = sha256(
        json.dumps(result, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    return {
        "sha256": digest,
        "cases": len(result),
        "article_families": 30,
        "version": "sem002-r1-zh-v1",
    }, result
