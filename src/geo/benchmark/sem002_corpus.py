"""Frozen synthetic sentence-evidence exercises, authored before inference."""

import json
from hashlib import sha256

from geo.benchmark.longform import ROOT

ASSET = ROOT / "sem002_cases_zh.txt"


def corpus() -> tuple[dict, list[dict]]:
    cases = []
    for n, line in enumerate(ASSET.read_text(encoding="utf-8-sig").splitlines(), 1):
        (
            industry,
            subject,
            other,
            price,
            time,
            year,
            audience,
            items,
            marketing,
            filler,
        ) = line.split("|")
        change = str(int(price) + 17)
        observations = [
            f"{subject}价格为{price}元。{other}价格为{change}元。",
            f"{subject}仅适用于以下人员：{audience}。",
            f"{subject}设有以下服务项目：{items}",
            f"{subject}在{year}年开放，收到申请后{time}天内回复，且须先核验登记。{subject}不含住宿。",
            f"{marketing}上期和本期的两个团队交接后，下一轮由它发出通知。",
            filler,
        ]
        text = f"# {subject}业务条款\n\n" + "\n\n".join(observations) + "\n"
        if n <= 6:
            annotated = [
                (f"{subject}价格是多少？", "SUPPORTED", (0,), "数字归属"),
                (f"{subject}适合哪些人群？", "SUPPORTED", (1,), "限定条件"),
                (f"{subject}有哪些服务项目？", "SUPPORTED", (2,), "结构优化"),
                (f"{subject}在{year}年开放吗？", "SUPPORTED", (3,), "时间归属"),
                (f"{subject}包含住宿吗？", "SUPPORTED", (3,), "否定回答"),
                (
                    f"{subject}价格与退款条件分别是什么？",
                    "PARTIAL_SUPPORT",
                    (0,),
                    "多问题",
                ),
                (f"{subject}价格是{change}元吗？", "CONTRADICTED", (0,), "数字错配"),
                (
                    f"{subject}有独立第三方效果评价吗？",
                    "EXTERNAL_FACT_REQUIRED",
                    (),
                    "营销归属",
                ),
                ("它具体什么时候发通知？", "UNKNOWN", (), "跨段指代"),
                ("这款雷达的电离层漂移如何校正？", "IRRELEVANT", (), "跨域"),
            ]
        else:
            annotated = [
                (f"购买{subject}要付多少钱？", "SUPPORTED", (0,), "同义价格"),
                (f"哪些人可参加或使用{subject}？", "SUPPORTED", (1,), "限定条件"),
                (f"请列出{subject}提供的课程或服务。", "SUPPORTED", (2,), "结构优化"),
                (
                    f"{subject}在{int(year) + 1}年开放吗？",
                    "EXTERNAL_FACT_REQUIRED",
                    (),
                    "时间错配",
                ),
                (f"{subject}不含住宿是真的吗？", "SUPPORTED", (3,), "否定保持"),
                (f"{subject}价格是多少；能否退款？", "PARTIAL_SUPPORT", (0,), "多问题"),
                (f"{other}的价格是{price}元吗？", "CONTRADICTED", (0,), "主体错配"),
                (f"{subject}值不值得选择？", "EXTERNAL_FACT_REQUIRED", (), "营销归属"),
                ("后来由它负责通知，指的是哪个团队？", "UNKNOWN", (), "跨段指代"),
                ("能否列出小行星撞击频率？", "IRRELEVANT", (), "跨域"),
            ]
        for i, (query, label, refs, kind) in enumerate(annotated, 1):
            cases.append(
                {
                    "id": f"S2-{n:02}-{i:02}",
                    "family": f"S2-{n:02}",
                    "template_family": "TERMS_DIRECT_QUERIES"
                    if n <= 6
                    else "DECISION_PARAPHRASES",
                    "split": "development" if n <= 6 else "holdout",
                    "industry": industry,
                    "text": text,
                    "query": query,
                    "status": label,
                    "kind": kind,
                    "reference_paragraphs": [observations[j] for j in refs],
                    "annotation": "AUTHORED_SYNTHETIC_EXPECTATION_NOT_INDEPENDENT_GOLD",
                }
            )
    encoded = json.dumps(cases, ensure_ascii=False, sort_keys=True).encode()
    return {
        "sha256": sha256(encoded).hexdigest(),
        "size": len(cases),
        "version": "geo-sem-002-zh-1",
    }, cases
