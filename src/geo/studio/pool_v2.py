"""Source-bound research extensions. Never grants save or publication rights."""

import re

from geo.build_strategy import fingerprint
from geo.studio.core002_patch import check, patch, replay
from geo.studio.rd4_workbench import eligible


def diagnose(t, qs):
    ps = list(re.finditer(r"[^\n]+", t))
    spans = []
    for i, m in enumerate(ps):
        line = m[0]
        h = m.start()
        for feature, rx in {
            "标题": r"^#+ ",
            "条件": r"如|仅|僅|除外|限于|時|期间|工作日",
            "数字": r"\d+(?:\.\d+)?(?:年|月|日|千瓦|分钟|%|公里|元|小时|℃)?",
            "否定": r"不|無|无|未|禁止",
            "来源": r"据|據|来源|來源|引用",
            "指代": r"^(?:它|他|她|其|该|該|此|这|這)",
            "比较": r"相较|高于|低于|相比|优于|大於|小於",
            "时间": r"\d{4}年|截至|自从|過期",
            "边界": r"例外|除非|不含|不適用|不适用",
        }.items():
            spans.extend(
                [feature, i, h + a.start(), h + a.end()] for a in re.finditer(rx, line)
            )
    anchors = [eligible(t, [q])["choices"] for q in qs]
    return {
        "length": len(t),
        "blocks": [m.span() for m in ps],
        "signals": spans,
        "sentences": [m.span() for m in re.finditer(r"[^。？！\n]+[。？！]", t)],
        "query_spans": [[u["span"] for u in group] for group in anchors],
        "repeated": len(ps) - len({m[0] for m in ps}),
        "evidence_validity": "UNKNOWN",
        "boundaries": [m.start() for m in ps if m.start() >= 256],
    }


def additions(t, qs, fmt="markdown", frozen=()):
    if frozen or fmt == "html" or re.search(r"[<>\x60|\[\]]|(?m:^[#>*+-])", t):
        return []
    used = {re.sub(r"\s", "", q) for q in re.findall(r"问：([^\n]+)", t)}
    seen = {t}
    out = []
    spans = []

    def put(method, op, a, b, text, kind):
        try:
            p = patch(t, a, b, text, kind, method)
        except ValueError as e:
            if str(e) != "move drift":
                raise
            return
        v = replay(t, p)
        if v in seen or replay(v, p, undo=True) != t:
            return
        seen.add(v)
        gate, reason, wp = check(t, v, qs)
        out.append(
            {
                "name": method,
                "operation": op,
                "text": v,
                "patch": p,
                "gate": gate,
                "wp": wp,
                "reason": reason,
                "identity": fingerprint(v),
            }
        )

    for j, q in enumerate(qs[:2]):
        if re.search(r"[\n\r<>\x60|\[\]]", q) or re.sub(r"\s", "", q) in used or q in t:
            continue
        choices = eligible(t, [q], fmt, frozen)["choices"]
        if not choices:
            continue
        u = choices[0]
        a, b = u["span"]
        s = t[a:b]
        if t.count(s) != 1 or not s.endswith("。"):
            continue
        if a and not re.match("其|该|此|他|她|它|这|但|該|這|上述|其中", s):
            put(f"lead{j}", "OP_01A", 0, b, s + "\n\n" + t[:a], "MOVE_EXACT_SPAN")
        if len(t) > len(s) * 3 and not re.match("其|该|此|他|她|它|这|但|該|這", s):
            put(
                f"summary{j}",
                "OP_02B",
                0,
                b,
                "要点：\n" + s + "\n\n" + t[:a],
                "EXTRACTIVE_SUMMARY",
            )
        if any(a < y and x < b for x, y, _ in spans):
            continue
        repl = "\n\n问：" + q + "\n答：" + s + "\n\n"
        put(f"single{j}", "OP_03B", a, b, repl, "QUESTION_ANSWER")
        spans.append((a, b, repl))
        used.add(re.sub(r"\s", "", q))
    if len(spans) == 2:
        (a, b, l), (c, d, r) = sorted(spans)
        first = t[:a] + l + t[b:]
        if (
            check(t, first, qs)[0] == "PASS"
            and check(first, t[:a] + l + t[b:c] + r + t[d:], qs)[0] == "PASS"
        ):
            put("two_slots", "OP_03B", a, d, l + t[b:c] + r, "QUESTION_ANSWER")
    return out
