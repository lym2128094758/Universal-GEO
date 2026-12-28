"""Live preview guard. Preserve V4-R1 and S1 results as immutable comparators."""

import re

from geo.studio.engine_v4_decision import decide
from geo.studio.engine_v4_plan import expanded

VERSION = "V4-S2"
QUANTITY = re.compile(
    r"多少|几(?:元|个|名|人|台|米|瓦|年|岁)|幾(?:元|個|名|人|台|米|瓦|年|歲)|价格|價錢|價[格錢]|費用|费用|金额|金額"
)
LIMIT = re.compile(
    r"不(?:是|为|為|等于|等於|超过|超過|少于|低于|高于|高於|足)|[並并]?非|未达|不满|至多|至少|上限|下限|最高|最低|超过|超過|大于|小于|多于|约为|約為|[约約≈<>≤≥]|起价|起價|\d+(?:元|万元)起"
)
PAST = re.compile(
    r"曾(?:经|經)?|原[为為是]|过去|過去|旧价|舊價|此前|以往|原价|原價|之前|上年度|去年|截至|当时|當時|原先|早期|昔日|已[经經]?停止|撤[消銷销]|作废|失效|废止|更正|停售|取消|变更为|改为|改為"
)


def issue(t, row):
    if row["operation"] not in ("E06", "conditional_qa", "joint"):
        return None
    if len(row["ranges"]) != len(row["targets"]):
        return "QUESTION_BINDING"
    for (a, b), q in zip(row["ranges"], row["targets"], strict=True):
        evidence = t[a:b]
        if PAST.search(evidence):
            return "HISTORICAL_VALUE"
        if QUANTITY.search(q) and (
            LIMIT.search(evidence)
            or not re.search(r"[0-9零一二三四五六七八九十百千万亿兩两]", evidence)
        ):
            return "EXACT_VALUE_UNPROVEN"
    return None


def preview(t, qs, *, frozen=(), extra=None):
    out = expanded(t, qs, frozen=frozen, extra=extra)
    out["selector_version"] = VERSION
    for r in out["candidates"]:
        reason = issue(t, r)
        if reason is None:
            continue
        old = r["proof"]
        state = "HARD_BLOCK" if old["state"] == "HARD_BLOCK" else "REVIEW_REQUIRED"
        r.update(
            eligible=False,
            risk=state if r["gate"] == "PASS" else r["gate"],
            proof=old
            | {
                "state": state,
                "proof_status": state,
                "scope_version": VERSION,
                "reasons": [*old["reasons"], reason],
            },
        )
    if out["blocked"]:
        return out
    choice = decide(out)["winners"]["constrained"]
    if choice != out["selected_id"]:
        out.update(
            selected_id=choice,
            reason="问答涉及时效、否定或限定，无法证明精确答案。已改选"
            + next(x["name"] for x in out["candidates"] if x["id"] == choice)
            + "。",
        )
    return out
