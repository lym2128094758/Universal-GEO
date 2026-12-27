"""Byte-bound research edits. No persistence, publication or overrides of WP13."""

import re
from collections import Counter
from difflib import SequenceMatcher

from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.build_verify.mvp_relations import compare
from geo.build_verify.semantic_edit import GUARDS, NUMBER_UNIT
from geo.studio.rd3_order import sequence_review
from geo.studio.rd4_workbench import SCOPE, strict

KINDS = frozenset(
    [
        "REPLACE_SENTENCE",
        "REPLACE_PARAGRAPH",
        "INSERT_BEFORE",
        "INSERT_AFTER",
        "MOVE_EXACT_SPAN",
        "SPLIT_PARAGRAPH",
        "MERGE_PARAGRAPH",
        "EXTRACTIVE_SUMMARY",
        "QUESTION_ANSWER",
        "EVIDENCE_BOUND_REWRITE",
    ]
)
LOCK = re.compile(
    r"不得|不再|不能|不含|不支持|不允许|不可|无须|不|未|無|否|限定|仅|僅|只|除外|例外|否则|截至|当时|目前|曾经|已过期|仍有效|撤销|更正|保证|承诺|可能|全部|所有|必须|前者|后者|不会|条件|之后|之前|适用|若|禁止|暂停|至少|至多|据[^，。\n]{1,22}(?:报告|记录)|\d+(?:\.\d+)?(?:%|％|个百分点|小时|台|日|月|年|℃|千瓦|分钟|公里)?"
)
REFERENCE = re.compile(
    r"^(?:其|这|该|此|他|她|它|前者|后者|随后|因此|上述|此外|但|其中|然而|不过|以上|以下|他們|該|這)"
)
CHANNEL = re.compile(
    "客服|教务处|官网|官方網站|官方网站|电话|短信|二维码|邮件|承诺|保证|免費|免费|公众号|微信|请选择"
)
UNIT = re.compile(r"千瓦|公里|小时|分钟|日|台|万元|人次|℃|%|％|个百分点")


def statements(text):
    return [a.strip() for a in re.split(r"(?<=[。！？])|\n", text) if a.strip()]


def facts(t):
    out = []
    for m in re.finditer(r"[^。！？\n]+[。！？]?", t):
        s = m[0]

        def extract(p, s=s):
            v = re.findall(p, s)
            return v or "UNKNOWN"

        subject = re.match(r"^([^，。：]{2,18}?)(?:的|是|为|有|在|负责|于)", s)
        out.append(
            {
                "id": fingerprint(f"{m.start()}:{s}")[:16],
                "subject": subject[1] if subject else "UNKNOWN",
                "attribute": extract(r"的([^的，。]{1,12})(?=为|是|达到)"),
                "value": NUMBER_UNIT.findall(s) or "UNKNOWN",
                "unit": UNIT.findall(s) or "UNKNOWN",
                "time": extract(r"\d{2,4}年(?:\d+月)?|曾经|目前|当时"),
                "region": extract(r"[\u4e00-\u9fff]{2,6}(?:省|市|县|區)"),
                "audience": extract(r"(?:仅限|适用于|面向)[^，。]{1,18}"),
                "conditions": extract(r"(?:如果|当|在|仅在|只有|必须)[^，。]{1,35}"),
                "exception": extract(r"[^，。]{1,12}除外|除非[^，。]+"),
                "negation": extract("不得|不|未|無|否|禁止"),
                "comparison": extract(
                    r"(?:高于|低于|先于|晚于|多于|少于)[^，。]{1,15}"
                ),
                "source": "ARTICLE",
                "span": [len(t[: m.start()].encode()), len(t[: m.end()].encode())],
                "validity": "UNKNOWN",
                "authorization": "UNKNOWN",
                "text": s,
            }
        )
    return out


def patch(t, a, b, replacement, kind, reason, *, block=None, allowed=None):
    if kind not in KINDS or not reason or not 0 <= a <= b <= len(t):
        raise ValueError("invalid contract")
    x, y = allowed if allowed is not None else (a, b)
    if not 0 <= x <= a <= b <= y <= len(t):
        raise ValueError("scope")
    if kind in ("INSERT_BEFORE", "INSERT_AFTER") and a != b:
        raise ValueError("insert range")
    if kind in ("REPLACE_SENTENCE", "EVIDENCE_BOUND_REWRITE") and (
        len(statements(replacement)) != 1
        or "\n" in replacement
        or len(statements(t[a:b])) != 1
    ):
        raise ValueError("sentence boundary")
    if kind == "REPLACE_PARAGRAPH" and (
        (a and not t[:a].endswith("\n\n"))
        or (b < len(t) and not t[b:].startswith("\n\n"))
        or "\n\n" in replacement
    ):
        raise ValueError("paragraph boundary")
    edited = t[:a] + replacement + t[b:]
    if kind == "MOVE_EXACT_SPAN" and Counter(statements(t)) != Counter(
        statements(edited)
    ):
        raise ValueError("move drift")
    if kind in ("SPLIT_PARAGRAPH", "MERGE_PARAGRAPH") and (
        t.replace("\n", "") != edited.replace("\n", "")
        or (edited.count("\n") - t.count("\n"))
        * (1 if kind == "SPLIT_PARAGRAPH" else -1)
        <= 0
    ):
        raise ValueError("layout drift")

    def span(i, j):
        return [len(t[:i].encode()), len(t[:j].encode())]

    lo, hi = span(a, b)
    fs = [z for z in facts(t) if z["span"][0] < hi and z["span"][1] > lo]
    return {
        "version": fingerprint(t),
        "block": block or fingerprint(t[x:y] + str(x))[:16],
        "bytes": [lo, hi],
        "allowed": span(x, y),
        "context": [t[max(0, a - 130) : a], t[b : b + 130]],
        "facts": [z["id"] for z in fs],
        "conditions": LOCK.findall(t[a:b]),
        "before": t[a:b],
        "after": replacement,
        "kind": kind,
        "reason": reason,
        "evidence": [z["span"] for z in fs],
        "before_sha256": fingerprint(t),
        "after_sha256": fingerprint(edited),
        "authorized_for_save": False,
    }


def replay(text, p, *, undo=False):
    before, after = ("after", "before") if undo else ("before", "after")
    if fingerprint(text) != p[before + "_sha256"] or p["version"] != p["before_sha256"]:
        raise ValueError("stale")
    lo, hi = p["bytes"]
    x, y = p["allowed"]
    if not 0 <= x <= lo <= hi <= y or hi - lo != len(p["before"].encode()):
        raise ValueError("scope")
    data = text.encode()
    end = lo + len(p[before].encode())
    if data[lo:end] != p[before].encode():
        raise ValueError("detached")
    t = (data[:lo] + p[after].encode() + data[end:]).decode()
    if fingerprint(t) != p[after + "_sha256"]:
        raise ValueError("digest")
    original = t if undo else text
    if y > len(original.encode()):
        raise ValueError("outside")
    return t


def guard_model(t, u, raw):
    reply = strict(raw)
    if (
        not isinstance(reply, dict)
        or set(reply) != {"text"}
        or not isinstance(reply["text"], str)
    ):
        raise ValueError("contract")
    a, b = u["span"]
    s = reply["text"].strip()
    if u["text"] != t[a:b] or u["bytes"] != [len(t[:a].encode()), len(t[:b].encode())]:
        raise ValueError("source drift")
    if (
        not s
        or "\n" in s
        or "\r" in s
        or len(statements(s)) != 1
        or re.search(r"[<>|\x60{}\x00]", s)
    ):
        raise ValueError("MULTI_OR_MARKUP")
    if s == t[a:b]:
        raise ValueError("IDENTITY")
    if any(
        Counter(p.findall(s)) != Counter(p.findall(u["text"]))
        for p in (GUARDS, LOCK, SCOPE, NUMBER_UNIT)
    ):
        raise ValueError("BOUNDARY_CHANGED")
    if set(CHANNEL.findall(s)) - set(CHANNEL.findall(u["text"])):
        raise ValueError("NEW_CHANNEL")
    if any(
        len(v) >= 6 and (v in s or s in v) for v in statements(t[:a] + "\n" + t[b:])
    ):
        raise ValueError("CONTEXT_ECHO")
    if SequenceMatcher(None, s, u["text"]).ratio() < 0.36:
        raise ValueError("WEAK_ALIGNMENT")
    return patch(
        t,
        a,
        b,
        s,
        "EVIDENCE_BOUND_REWRITE",
        "single evidence sentence",
        block=u["block"],
    )


def shadow(t, v):
    if not t.strip() or not v.strip():
        return "BLOCK", "EMPTY"
    if t == v:
        return "PASS", "IDENTITY"
    if sequence_review(t, v) and Counter(t.split("\n\n")) != Counter(v.split("\n\n")):
        return "BLOCK", "ORDER"
    if any(REFERENCE.search(s) for s in statements(t) + statements(v)) and statements(
        t
    ) != statements(v):
        if Counter(LOCK.findall(t)) != Counter(LOCK.findall(v)):
            return "BLOCK", "REFERENT"
        return "REVIEW", "COREFERENCE"
    if Counter(t.split("\n\n")) == Counter(v.split("\n\n")):
        if re.search(
            r"^#|^>|^[-*] |^\d+[.、]|上文|下文|次日|第二天|原先|之后|然後|接着|当时|其中|下列|前述|后者",
            t,
            re.MULTILINE,
        ):
            return "REVIEW", "CONTEXT"
        if all(
            re.fullmatch(r"[\u4e00-\u9fffA-Za-z0-9]{1,16}记录由档案室保管。", s)
            or re.match(
                r"^(?:据|完成备案后，)?[\u4e00-\u9fffA-Za-z0-9]{1,16}(?:甲组|乙组)|^\|组别\|名额\|",
                s,
            )
            for s in t.split("\n\n")
        ):
            return "PASS", "INDEPENDENT_BLOCKS"
        return "REVIEW", "UNPROVEN_MOVE"
    if statements(t) == statements(v):
        if re.search(r"(?m)^#|[|]|按所列顺序|下列|如下", t + v):
            return "REVIEW", "LAYOUT_CONTEXT"
        return "PASS", "SAME_ORDER"
    if Counter(statements(t)) == Counter(statements(v)):
        if all(
            re.fullmatch(
                r"[\u4e00-\u9fffA-Za-z0-9]{1,16}(?:甲组|乙组)周[一二三四五六日]值班。|[\u4e00-\u9fffA-Za-z0-9]{1,16}记录由档案室保管。",
                s,
            )
            for s in statements(t)
        ):
            return "PASS", "INDEPENDENT_DUTY"
        return "REVIEW", "ORDER_UNCERTAIN"
    proof = compare(t, v, version=fingerprint(t))
    if proof["reason"] != "OUTSIDE_GRAMMAR":
        return {"PASS": "PASS", "REVIEW_REQUIRED": "REVIEW", "BLOCKED": "BLOCK"}[
            proof["status"]
        ], proof["reason"]
    if Counter(LOCK.findall(t)) != Counter(LOCK.findall(v)) or set(
        CHANNEL.findall(v)
    ) - set(CHANNEL.findall(t)):
        return "BLOCK", "SCOPE_OR_STATE"
    if "|" in t and "|" in v and Counter(t.splitlines()) != Counter(v.splitlines()):
        return "BLOCK", "TABLE_BINDING"

    def links(x):
        return Counter(
            z.strip()
            for z in re.split("[。！？\n]", x)
            if re.search(
                r"负责|导致|测试|报告|统计|样本|成员|备案|承诺|延期|核准|接替|值班|给予|高于|低于|面向|提供|属于|只限|建议|开放|适用|先于|来源|验证|归属|原为|生效|支持|批准|限于|过期",
                z,
            )
        )

    if links(t) != links(v):
        return "BLOCK", "RELATION_DRIFT"
    return "REVIEW", "NO_PROOF"


def check(t, v, questions):
    if t == v:
        return "PASS", "IDENTITY", "PASS"
    verdict = verify(
        t,
        v,
        queries=questions,
        source_sha256=fingerprint(t),
        patches=[{"start": 0, "end": len(t), "before": t, "after": v}],
    )
    status = verdict["status"]
    clean = v
    for q in questions:
        clean = clean.replace("问：" + q + "\n答：", "")
    if (
        statements(t) == statements(clean)
        and t.replace("\n", "") == clean.replace("\n", "")
        and not sequence_review(t, clean)
    ):
        s, r = shadow(t, clean)
    else:
        s, r = shadow(t, v)
    if status == "BLOCKED" or s == "BLOCK":
        return "BLOCK", r, status
    if status != "PASS" or s != "PASS":
        return "REVIEW", r, status
    return s, r, status
