"""Multi-label article types with evidence positions and no mandatory genre."""

import re

TYPES = {
    "GENERAL_EXPLANATION": r"科普|原理|是指|知识介绍",
    "EDUCATION_TRAINING": r"学员|学费|培训课程|招生|课时",
    "PRODUCT_OVERVIEW": r"产品概述|主要功能|产品介绍|新品|产品特点",
    "PARAMETER_SPECIFICATION": r"技术参数|额定|规格|工作温度|参数说明",
    "PRODUCT_COMPARISON": r"产品对比|横向比较|对比表|两款|型号对比",
    "BUYING_GUIDE": r"选购|购买指南|性价比|购买建议",
    "SERVICE_OVERVIEW": r"服务项目|服务对象|上门服务|受理范围",
    "INDUSTRY_ANALYSIS": r"行业分析|市场份额|市场规模|行业趋势",
    "NEWS_REPORT": r"记者|报道|消息称|近日|本报",
    "TECHNICAL_DOCUMENTATION": r"语法|API|浏览器兼容|技术文档|配置说明",
    "POLICY_EXPLANATION": r"政策解读|管理办法|主管部门|本规定|条款",
    "PROCEDURAL_GUIDE": r"操作指南|操作步骤|第一步|接下来|使用方法",
    "FAQ": r"常见问题|FAQ|(?:^|\n)问[：:]",
}


def article_types(text, layout):
    signals = {}
    rows = [
        b
        for b in layout["blocks"]
        if b["codepoints"] is not None and b["kind"] != "CODE"
    ]
    for entry in rows:
        start, end = entry["codepoints"]
        for key, pattern in TYPES.items():
            evidence = signals.setdefault(key, [])
            if len(evidence) == 5:
                continue
            for match in re.finditer(pattern, text[start:end], re.IGNORECASE):
                evidence.append(
                    {
                        "block_id": entry["id"],
                        "codepoints": [start + match.start(), start + match.end()],
                        "text": match[0],
                        "heading": entry["heading_level"] is not None,
                    }
                )
                if len(evidence) == 5:
                    break
    items = [
        {
            "type": key,
            "confidence": "MEDIUM"
            if len({r["block_id"] for r in rows}) > 1 or any(r["heading"] for r in rows)
            else "LOW",
            "evidence": rows,
        }
        for key, rows in signals.items()
        if rows
    ]
    headings = [r for r in rows if r["heading_level"] == 2]
    if len(text) >= 3000 and len(headings) >= 3:
        items.append(
            {
                "type": "LONG_COMPOSITE_ARTICLE",
                "confidence": "MEDIUM",
                "evidence": [
                    {"block_id": r["id"], "codepoints": r["codepoints"]}
                    for r in headings[:5]
                ],
            }
        )
    return {
        "supported_types": items,
        "unknown": not items,
        "required_strategy_gate": False,
        "source": "VERSION_BOUND_EXPLICIT_TEXT_MARKERS",
    }
