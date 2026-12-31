"""Article-only extractive edits. Positions below are Unicode offsets in the input."""

import re
from dataclasses import dataclass

from scripts.geo009_generate import BAD
from scripts.geo010_screen import enclosed

PARENTS = {"P": "0011", "A": "0002", "D": "0005", "I": "0009", "T": "0007"}
RATIOS = {"P": 8, "A": 8, "D": 5, "I": 5, "T": 5}
TIME = re.compile(
    r"(?:截至|自|于|在)?(?:公元前)?\d{3,4}年(?:\d{1,2}月(?:\d{1,2}日)?)?|现任|目前|曾经|现在|当时|现为|曾任"
)
LIMIT = re.compile(
    r"不|未|无|否|仅|只|并非|须|限于|除外|如果|可能|通常|至少|最多|约|据称|根据|必须|截至"
)
LINK = re.compile(
    r"^(?:但|其|这|该|因而|因此|于是|所以|他|她|它|而|与此|其中|随后|不过|此外|同时|否则|若|即使|只有|除非|上述|由此|然而)"
)
FACT = re.compile(
    r"^(?P<name>《[^《》\n。]{1,20}》|[A-Za-z0-9\u3400-\u9fff·]{2,20}?)(?P<alias>（[^（）\n。]{0,90}）|\([^()\n。]{0,90}\))?[，,]?(?P<time>(?:于|自|在)?\d{3,4}年(?:\d{1,2}月)?|目前|曾经|现任|曾任|现为)?(?P<rel>是|为|為|指的是|指|属于|位于|位於|又称|亦称|简称|原名|成立于|创立于|始建于|建于|隶属于|坐落于|出生于|担任|成立|开始|成为|获得|设立|建成|包括|分为|拥有|由)(?P<object>.+)[。！？]$"
)
DEFS = {"是", "为", "為", "指的是", "指", "属于", "又称", "亦称", "简称"}
TERM = re.compile(
    r"《[^《》\n。]{1,16}》|[A-Za-z][A-Za-z0-9-]{1,15}|(?:又称|简称|亦称|原名)([\u3400-\u9fff]{2,10})(?=[，。；、）])"
)


@dataclass(frozen=True)
class Fact:
    start: int
    end: int
    sentence: str
    subject: str
    rel: str
    obj: str
    limits: tuple
    times: tuple
    terms: tuple


def bind(s):
    facts = []
    for m in re.finditer(r"[^。！？\n]+[。！？]", s):
        t = m[0].strip()
        z = FACT.fullmatch(t)
        if (
            not z
            or enclosed(t)
            or BAD.search(z["name"])
            or LINK.search(t)
            or not re.search(r"[a-zA-Z\u3400-\u9fff]", z["name"])
        ):
            continue
        if re.search(
            r"(?:并非|不是|没有|不|未|如果|可能|只有|因为|尽管|虽然|截至|据称|约|年|月|日)$",
            z["name"],
        ):
            continue
        a = m.start() + len(m[0]) - len(m[0].lstrip())

        def spans(pattern, t=t, a=a):
            return tuple((a + x.start(), a + x.end()) for x in pattern.finditer(t))

        terms = [z["name"]]
        terms.extend(
            v[1] or v[0] for v in TERM.finditer(t) if (v[1] or v[0]) not in z["name"]
        )
        facts.append(
            Fact(
                a,
                a + len(t),
                t,
                z["name"],
                z["rel"],
                z["object"],
                spans(LIMIT),
                spans(TIME),
                tuple(dict.fromkeys(terms)),
            )
        )
    return facts


def pair(s, f):
    m = re.match(r"[^。！？\n]+[。！？]", s[f.end :])
    if (
        not m
        or enclosed(m[0])
        or LINK.search(m[0])
        or re.search("如果|虽然|除非|倘若|只有", f.sentence)
    ):
        return None
    return m[0]


def allowed(s, f, op):
    if op == "P":
        return bool(pair(s, f))
    if op == "A":
        return not re.match("原为|据|后来", f.sentence) and not LINK.match(
            s[f.end :].lstrip()
        )
    if op == "D":
        return f.rel in DEFS
    if op == "I":
        return len(f.terms) >= 2
    return bool(f.times)


VERSIONS = ("v1", "v2", "v3", "v4", "v5")


def propose(s, facts, op, version):
    if version not in VERSIONS or op not in PARENTS:
        raise ValueError("unknown edit")
    if version == "v4":
        return anchored(s, facts, op)
    if version == "v5":
        return contextual(s, facts, op)
    if version in ("v2", "v3"):
        return local_edit(s, facts, op, version)
    for f in facts:
        if f.start or not allowed(s, f, op):
            continue
        second = pair(s, f)
        if op == "P":
            end = f.end + len(second)
            t = "- " + f.sentence + "\n- " + second + "\n\n" + s[end:]
        elif op == "A":
            t = "摘要\n" + f.sentence + "\n\n" + s
        elif op == "D":
            t = "**" + f.sentence + "**\n\n" + s[f.end :]
        elif op == "I":
            t = "索引：" + "、".join(f.terms[:2]) + "\n\n" + s
        else:
            a, b = f.times[0]
            t = s[:a] + "**" + s[a:b] + "**" + s[b:]
        return f, t
    return None, None


def prove(s, f, t, op, version):
    """Reconstruct from a separately checked edit boundary, not a semantic verdict."""
    if (
        version not in VERSIONS
        or op not in PARENTS
        or f not in bind(s)
        or (version not in ("v4", "v5") and not allowed(s, f, op))
        or s[f.start : f.end] != f.sentence
        or s == t
    ):
        return False
    if version == "v4":
        return check_anchor(s, f, t, op)
    if version == "v5":
        return check_context(s, f, t, op)
    if version in ("v2", "v3"):
        return check_local(s, f, t, op, version)
    if f.start:
        return False
    if op == "P":
        second = pair(s, f)
        head, sep, tail = t.partition("\n\n")
        return bool(
            sep
            and head.splitlines() == ["- " + f.sentence, "- " + second]
            and f.sentence + second + tail == s
        )
    if op == "A":
        a, sep, b = t.partition("\n\n")
        return bool(sep and a == "摘要\n" + f.sentence and b == s)
    if op == "D":
        a, sep, b = t.partition("\n\n")
        return bool(
            sep and a == "**" + f.sentence + "**" and a[2:-2] + b == s and f.rel in DEFS
        )
    if op == "I":
        head, sep, rest = t.partition("\n\n")
        return bool(
            sep
            and rest == s
            and head == "索引：" + "、".join(f.terms[:2])
            and all(v in f.sentence for v in f.terms[:2])
        )
    a, b = f.times[0]
    return (
        TIME.fullmatch(s[a:b]) is not None
        and t[:a] == s[:a]
        and t[a : b + 4] == "**" + s[a:b] + "**"
        and t[b + 4 :] == s[b:]
    )


def local_edit(s, facts, op, version):
    """v2 uses intact original units, v3 prefers bound internal evidence."""
    choices = [
        f
        for f in facts
        if allowed(s, f, op) and (not f.start or s[f.start - 1] in "。！？\n")
    ]
    if version == "v3":
        choices = [
            f for f in choices if f.start and not LINK.match(s[f.end :].lstrip())
        ]
        choices.sort(
            key=lambda f: (-len(f.limits) - len(f.times), len(f.sentence), f.start)
        )
    for f in choices:
        left, unit, right = s[: f.start], f.sentence, s[f.end :]
        if op == "P":
            second = pair(s, f)
            rest = right[len(second) :]
            if not rest or LINK.match(rest.lstrip()):
                continue
            text = left + ("\n\n" if left else "") + unit + second + "\n\n" + rest
        elif op == "A":
            if version == "v2":
                if left:
                    continue
                text = "要点：\n" + unit + "\n\n" + right
            else:
                if len(unit) + 5 > min(120, len(s) * 8 // 100):
                    continue
                text = "要点：\n" + unit + "\n" + s
        elif op == "I":
            tokens = sorted(f.terms[1:], key=len)
            if version == "v2":
                text = s + "\n\n速查：" + f.subject + "、" + tokens[0]
            else:
                text = "原文术语：" + f.subject + "、" + tokens[0] + "\n" + s
        elif op == "D":
            text = left + ("\n\n" if left else "") + "定义：\n" + unit + "\n\n" + right
        else:
            text = left + ("\n" if left else "") + "时间记录：\n" + unit + "\n" + right
        return f, text
    return None, None


def check_local(s, f, t, op, version):
    if version == "v3" and (not f.start or LINK.match(s[f.end :].lstrip())):
        return False
    left = s[: f.start]
    right = s[f.end :]
    unit = f.sentence
    if f.start and s[f.start - 1] not in "。！？\n":
        return False
    if op == "P":
        second = pair(s, f)
        tail = right[len(second) :]
        return bool(
            tail
            and not LINK.match(tail.lstrip())
            and t.split("\n\n") == ([left] if left else []) + [unit + second, tail]
        )
    if op == "A":
        if version == "v2":
            return not left and t.partition("\n\n") == (
                "要点：\n" + unit,
                "\n\n",
                right,
            )
        head, sep, body = t.removeprefix("要点：\n").partition("\n")
        return bool(
            t.startswith("要点：\n")
            and head == unit
            and sep
            and body == s
            and not LINK.match(right.lstrip())
        )
    if op == "I":
        if version == "v2":
            body, sep, terms = t.rpartition("\n\n速查：")
        else:
            terms, sep, body = t.removeprefix("原文术语：").partition("\n")
            if not t.startswith("原文术语："):
                return False
        return bool(
            body == s
            and sep
            and terms.split("、") == [f.subject, min(f.terms[1:], key=len)]
            and all(x in unit for x in terms.split("、"))
        )
    label = "定义：\n" if op == "D" else "时间记录：\n"
    gap = "\n\n" if op == "D" else "\n"
    before, sep, rest = t.partition(label)
    return bool(
        sep
        and before == left + (gap if left else "")
        and rest.startswith(unit + gap)
        and rest[len(unit + gap) :] == right
        and (f.rel in DEFS if op == "D" else f.times)
    )


def alias(f):
    # Whole parenthesized name only. Never select a word out of a multiword title.
    m = re.match(r"(?:（([^（）\n]+)）|\(([^()\n]+)\))", f.sentence[len(f.subject) :])
    if m:
        value = m[1] or m[2]
        if (
            re.fullmatch(r"[A-Za-z][A-Za-z0-9.' -]{1,47}", value)
            and value.strip() == value
            and value.casefold() not in {"the", "an", "of", "and", f.subject.casefold()}
        ):
            return value
    return None


def chain(s, f):
    """Keep the adjacent statements and their qualifiers together, no reordering."""
    end = f.end
    while end < len(s):
        m = re.match(r"[^。！？\n]+[。！？]", s[end:])
        if not m or enclosed(m[0]):
            return None
        if end > f.end and not LINK.match(m[0]) and FACT.fullmatch(m[0]):
            break
        end += len(m[0])
        if end - f.start > 512:
            return None
    return end if end > f.end else None


def anchored(s, facts, op):
    for f in facts:
        if s.count(f.sentence) != 1 or (f.start and s[f.start - 1] not in "。！？\n"):
            continue
        a, b = f.start, f.end
        if op == "P":
            b = chain(s, f)
            if not b:
                continue
            label = "相关事实：\n"
        elif op == "A":
            if a or not allowed(s, f, "A"):
                continue
            label = "摘要："
        elif op == "D":
            if f.rel not in DEFS:
                continue
            label = "释义："
        elif op == "I":
            term = alias(f)
            if not term:
                continue
            label = "术语：" + f.subject + "、" + term + "\n"
        else:
            if not f.times or not f.limits:
                continue
            label = "时间与条件："
        sep = "\n" if a else ""
        return f, s[:a] + sep + label + s[a:b] + (
            "\n" if op == "P" and b < len(s) else ""
        ) + s[b:]
    return None, None


def check_anchor(s, f, t, op):
    a = f.start
    if s.count(f.sentence) != 1 or (a and s[a - 1] not in "。！？\n"):
        return False
    head = s[:a] + ("\n" if a else "")
    if not t.startswith(head):
        return False
    rest = t[len(head) :]
    if op == "P":
        end = chain(s, f)
        if not end or not rest.startswith("相关事实：\n"):
            return False
        body = rest[len("相关事实：\n") :]
        return (
            body[: end - a] == s[a:end]
            and body[end - a :] == ("\n" if end < len(s) else "") + s[end:]
        )
    if op == "I":
        label, sep, body = rest.partition("\n")
        return bool(
            alias(f)
            and sep
            and label.split("、") == ["术语：" + f.subject, alias(f)]
            and body == s[a:]
        )
    if op == "A" and (a or not allowed(s, f, "A")):
        return False
    if op == "D" and f.rel not in DEFS:
        return False
    if op == "T" and not (f.times and f.limits):
        return False
    label, sep, body = rest.partition("：")
    return bool(
        sep
        and label == {"A": "摘要", "D": "释义", "T": "时间与条件"}[op]
        and body == s[a:]
    )


def repeated(f, s):
    # Exact, balanced work title occurring independently twice in the article.
    return next(
        (
            x
            for x in f.terms[1:]
            if x.startswith("《") and x.endswith("》") and s.count(x) >= 2
        ),
        None,
    )


def contextual(s, facts, op):
    for f in facts:
        if s.count(f.sentence) != 1 or (f.start and s[f.start - 1] not in "。！？\n"):
            continue
        left, right = s[: f.start], s[f.end :]
        if op == "I":
            term = alias(f) or repeated(f, s)
            if not term:
                continue
            text = s + "\n索引：" + f.subject + "、" + term
        elif op == "A":
            if not allowed(s, f, op) or len(f.sentence) + 4 > min(
                len(s) * 8 // 100, 120
            ):
                continue
            text = s + "\n摘录：" + f.sentence
        elif op == "P":
            end = chain(s, f)
            if not end or not (left or end < len(s)):
                continue
            text = (
                left
                + ("\n" if left else "")
                + "【"
                + f.subject
                + "】\n"
                + s[f.start : end]
                + ("\n" if end < len(s) else "")
                + s[end:]
            )
        elif op == "D":
            if f.rel not in DEFS or LINK.match(right.lstrip()):
                continue
            text = left + ("\n" if left else "") + "▎" + f.sentence + "\n" + right
        else:
            if (
                not f.times
                or not re.search(r"\d{3,4}年", f.sentence)
                or LINK.match(right.lstrip())
            ):
                continue
            text = (
                left + ("\n" if left else "") + "【时间】" + f.sentence + "\n" + right
            )
        return f, text
    return None, None


def check_context(s, f, t, op):
    if s.count(f.sentence) != 1 or (f.start and s[f.start - 1] not in "。！？\n"):
        return False
    if op in ("I", "A"):
        body, sep, note = t.rpartition("\n")
        if not sep or body != s:
            return False
        if op == "A":
            return allowed(s, f, op) and note == "摘录：" + f.sentence
        term = alias(f) or repeated(f, s)
        return bool(
            term
            and note.split("、") == ["索引：" + f.subject, term]
            and term in f.sentence
        )
    prefix = s[: f.start] + ("\n" if f.start else "")
    if not t.startswith(prefix):
        return False
    piece = t[len(prefix) :]
    if op == "P":
        end = chain(s, f)
        title, sep, rest = piece.partition("\n")
        if (
            not end
            or not sep
            or not (f.start or end < len(s))
            or title != "【" + f.subject + "】"
        ):
            return False
        return (
            rest[: end - f.start] == s[f.start : end]
            and rest[end - f.start :] == ("\n" if end < len(s) else "") + s[end:]
        )
    head, sep, rest = piece.partition("\n")
    if not sep or rest != s[f.end :] or LINK.match(rest.lstrip()):
        return False
    if op == "D":
        return f.rel in DEFS and head == "▎" + f.sentence
    return bool(
        f.times
        and re.search(r"\d{3,4}年", f.sentence)
        and head == "【时间】" + f.sentence
    )
