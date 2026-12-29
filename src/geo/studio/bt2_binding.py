"""Conservative query classification and query-to-source binding."""

import re

from geo.studio.engine_v3_lab import grams
from geo.studio.fix001_qa import relation as legacy_relation

PATTERNS = (
    ("definition", r"是什么|是什麼|什么是|什麼是|指什么|定義|定义"),
    ("price", r"价|價|費|费|多少钱|多少錢|押金"),
    ("time", r"何时|何時|什么时候|什麼時候|哪一年|何年|哪年|日期|时间|時間"),
    ("procedure", r"怎么|如何|怎麼|步骤|步驟|先做|流程"),
    ("audience", r"人群|适用|適用|年齡|年龄|哪些人"),
    ("service", r"服务|服務|包含|包括|涵盖|涵蓋"),
    ("advantage", r"优点|優點|优势|優勢|缺点|缺點"),
    ("comparison", r"相比|差别|差別|差异|差異|比较|比較|区别|區別|更高"),
    ("parameter", r"功率|速度|人口|面积|面積|数量|數量|多少|规格|規格"),
    ("condition", r"条件|條件|工况|工況|标准|標準|需要"),
    ("exception", r"例外|除外|除非|不包含|不包括"),
    ("cause", r"為何|为何|为什么|為什麼|原因|导致|導致"),
    ("contact", r"电话|電話|联系|聯繫|邮箱|郵箱"),
    ("fact_check", r"是否|有无|有無|吗|嗎|真偽|真伪"),
)


def relation(source, a, b, question):
    result = legacy_relation(source, a, b, question)
    if re.search(
        r"舊方案|旧方案|老方案|舊版本|旧版本|老版本|旧口径|舊口徑|仍有效|本条适用|本條適用|需另|两项同时|兩項同時",
        source[:a] + source[b:],
    ):
        return result | {"status": "TIME_UNCLEAR", "reason": "OTHER_VERSION_OR_SCOPE"}
    return result


def analyze(source, questions, graph):
    if not isinstance(questions, (list, tuple)) or not 1 <= len(questions) <= 6:
        raise ValueError("questions")
    if any(not isinstance(q, str) or not q.strip() or len(q) > 180 for q in questions):
        raise ValueError("question")
    rows = []
    for q in questions:
        types = [label for label, pat in PATTERNS if re.search(pat, q)]
        keys = grams(q)
        relevant = []
        for f in graph["facts"]:
            overlap = len(keys & grams(f["text"]))
            if not overlap:
                continue
            relevant.append(
                (overlap + (4 if f["subject"] and f["subject"] in q else 0), f)
            )
        relevant = sorted(relevant, key=lambda r: (-r[0], r[1]["source_span"]))[:5]
        supporting = []
        signals = []
        for _, f in relevant:
            a, b = f["source_span"]
            z = relation(source, a, b, q)
            if z["status"] == "SUPPORTED" and f["review_state"] not in (
                "conflict",
                "expired",
            ):
                supporting.append(f)
            signals.append(z["status"])
        evidence = supporting if len(supporting) == 1 else [r[1] for r in relevant[:3]]
        if (
            any(f["review_state"] == "conflict" for f in evidence)
            or len(supporting) > 1
        ):
            status = "conflict"
        elif supporting:
            status = (
                "complete"
                if supporting[0]["authorization"]
                else "authorization_required"
            )
        elif any(f["review_state"] == "expired" for f in evidence):
            status = "expired"
        elif signals and all(s == "FALSE_PREMISE" for s in signals):
            status = "false_premise"
        elif evidence:
            status = "partial"
        else:
            status = "unanswerable"
        needed = tuple(sorted(f["source_span"] for f in evidence))
        width = (needed[-1][1] - needed[0][0]) if needed else 0
        covered = sum(b - a for a, b in needed)
        rows.append(
            {
                "question": q,
                "types": types or ["fact_lookup"],
                "multi_intent": bool(
                    len(types) > 1 or re.search("以及|並且|并且|另外|同時|同时", q)
                ),
                "status": status,
                "subjects": sorted(
                    {
                        f["subject"]
                        for f in evidence
                        if f["subject"] and f["subject"] in q
                    }
                ),
                "attributes": sorted(
                    {f["predicate"] for f in evidence if f["predicate"]}
                ),
                "constraints": [
                    m.group()
                    for m in re.finditer(
                        r"\d{4}年|截至|目前|现在|現時|若|是否|例外|不同|多少|条件|條件",
                        q,
                    )
                ],
                "evidence_ids": [f["fact_id"] for f in evidence],
                "spans": needed,
                "supported": len(supporting) == 1,
                "complete_proof": status == "complete",
                "evidence_distance": max(0, width - covered),
                "density": covered / width if width else 0.0,
                "width": width,
                "boundary_risk": any(a // 450 != (b - 1) // 450 for a, b in needed),
                "context_dependency": any(
                    f["review_state"] != "anchored" for f in evidence
                ),
            }
        )
    for row in rows:
        row["shared_evidence"] = sum(
            bool(set(r["evidence_ids"]) & set(row["evidence_ids"]))
            for r in rows
            if r is not row
        )
    return rows
