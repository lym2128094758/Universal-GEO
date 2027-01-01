"""Article-only generation and a separate inverse, scope and attribution verifier."""

import re
from dataclasses import dataclass

from scripts import geo011_ops as old
from scripts import geo012_graph as dep


@dataclass(frozen=True)
class Plan:
    op: str
    seed: int
    lo: int
    hi: int
    style: str


def seeds(g, op, i):
    n = g[i]
    if n.status != "EXPLICIT" or not n.text.startswith(n.owner) or not n.obj:
        return None
    if op == "P":
        if i + 1 >= len(g) or g[i + 1].owner != n.owner:
            return None
        return i + 1
    if op == "D" and n.relation not in old.DEFS:
        return None
    if op == "I" and not n.aliases:
        return None
    if op == "T" and not (n.tags[0] or n.tags[1] or n.tags[2] or n.tags[3]):
        return None
    return i


def propose(s, g, op, expand, style):
    options = []
    for i, n in enumerate(g):
        j = seeds(g, op, i)
        if j is None or s.count(n.text) != 1:
            continue
        lo, hi = dep.closure(g, i, j) if expand else (i, j)
        if dep.independent(g, lo, hi) != "PASS" or lo != i:
            continue
        if n.owner not in s[: n.a] and i and op == "D":
            continue
        if op == "A" and hi - lo > 2:
            continue
        if op == "P" and lo == 0 and hi == len(g) - 1:
            continue
        if op == "I" and not all(x in n.text for x in n.aliases):
            continue
        p = Plan(op, i, lo, hi, style)
        t, mark = render(s, g, p)
        if (
            not mark
            or mark in s
            or not 0 < len(t) - len(s) <= min(120, len(s) * old.RATIOS[op] // 100)
        ):
            continue
        # No questions, retrieval ranks or previous results are available here.
        priority = (int(s.count(n.owner) > 1), hi - lo if expand else 0, -n.a)
        if style == "compact":
            priority = (int(s.count(n.owner) > 1), -len(n.text), -n.a)
        options.append((priority, p, t, mark))
    if options:
        return max(options, key=lambda x: x[0])[1:]
    return None, None, None


def render(s, g, p):
    n = g[p.seed]
    a, b = g[p.lo].a, g[p.hi].b
    unit = s[a:b]
    left, right = s[:a], s[b:]
    gap = "\n" if left else ""
    tail = "\n" if right else ""
    if p.style == "compact":
        return compact(s, g, p)
    if p.style == "focus":
        return focus(s, g, p)
    if p.style == "block":
        marker = {
            "P": "【" + n.owner + "】",
            "A": "要点摘录：",
            "D": "**" + n.text + "**",
            "T": "【限定说明】",
        }.get(p.op)
        if p.op == "I":
            marker = "术语索引：" + n.owner + "、" + n.aliases[0]
            return marker + "\n" + s, marker
        if p.op == "D":
            content = marker + unit[len(n.text) :]
        else:
            content = marker + ("\n" if p.op == "P" else "") + unit
        return left + gap + content + tail + right, marker
    if p.op == "I":
        marker = "【" + n.owner + "、" + n.aliases[0] + "】"
        return left + gap + marker + "\n" + unit + tail + right, marker
    if p.op == "D":
        marker = "▎" + n.text
        content = marker + unit[len(n.text) :]
    elif p.op == "A":
        marker = "摘录：" + unit
        return s + "\n" + marker, marker
    elif p.op == "T":
        marker = "**" + unit + "**"
        content = marker
    else:
        marker = "一、" + n.owner + "\n"
        content = marker + unit
    return left + gap + content + tail + right, marker


def verify(s, t, p):
    """Parse the candidate at exact source coordinates. Do not call render."""
    if (
        not p
        or p.op not in old.PARENTS
        or p.style not in {"block", "inline", "focus", "compact"}
    ):
        return "BAD_OPERATION"
    g = dep.graph(s)
    if not (0 <= p.lo == p.seed <= p.hi < len(g)):
        return "BAD_RANGE"
    n = g[p.seed]
    if n.status != "EXPLICIT" or s.count(n.text) != 1:
        return "UNBOUND"
    end = p.seed + int(p.op == "P")
    if end >= len(g) or dep.closure(g, p.seed, end) != (p.lo, p.hi):
        return "OPEN_EDGE"
    check = dep.independent(g, p.lo, p.hi)
    if check != "PASS":
        return check
    check = extra(g, p.lo, p.hi, p.op)
    if check != "PASS":
        return check
    if p.style in ("focus", "compact"):
        projected = (parse_focus if p.style == "focus" else parse_compact)(s, t, g, p)
        if projected is None or dep.scope_change(s, projected) != "PRESERVED":
            return "FOCUS_DRIFT"
        return "PASS"
    a, b = n.a, g[p.hi].b
    left, right = s[:a], s[b:]
    prefix = left + ("\n" if left else "")
    suffix = ("\n" if right else "") + right
    unit = s[a:b]
    if p.op == "I":
        if not n.aliases or not all(z in n.text for z in (n.owner, n.aliases[0])):
            return "ALIAS"
        if p.style == "block":
            label, sep, rest = t.partition("\n")
            if (
                not sep
                or label != "术语索引：" + n.owner + "、" + n.aliases[0]
                or rest != s
            ):
                return "INDEX_DRIFT"
            return "PASS"
    if p.op == "A" and p.style == "inline":
        if (
            not t.startswith(s + "\n摘录：")
            or t[len(s) + 4 :] != unit
            or s.count(unit) != 1
        ):
            return "EXTRACTION_DRIFT"
        return "PASS"
    if not t.startswith(prefix) or not t.endswith(suffix) or len(t) <= len(s):
        return "OUTSIDE"
    mid = t[len(prefix) : len(t) - len(suffix)]
    block = p.style == "block"
    if p.op == "P":
        title, sep, body = mid.partition("\n")
        if (
            not sep
            or title != ("【" + n.owner + "】" if block else "一、" + n.owner)
            or p.lo == p.hi
        ):
            return "GROUP_DRIFT"
    elif p.op == "I":
        head, sep, body = mid.partition("\n")
        if not sep or head != "【" + n.owner + "、" + n.aliases[0] + "】":
            return "INDEX_DRIFT"
    elif p.op == "D":
        if n.relation not in old.DEFS or (a and n.owner not in left):
            return "DEFINITION"
        mark = "**" + n.text + "**" if block else "▎" + n.text
        if not mid.startswith(mark):
            return "DEFINITION_DRIFT"
        body = n.text + mid[len(mark) :]
    elif p.op == "A":
        if not mid.startswith("要点摘录："):
            return "SUMMARY_DRIFT"
        body = mid[len("要点摘录：") :]
    else:
        if not any(n.tags[:4]):
            return "NO_LIMIT"
        if block:
            if not mid.startswith("【限定说明】"):
                return "SCOPE_DRIFT"
            body = mid[len("【限定说明】") :]
        else:
            if not mid.startswith("**") or not mid.endswith("**"):
                return "SCOPE_DRIFT"
            body = mid[2:-2]
    if body != unit or left + body + right != s:
        return "INVERSE"
    delta = dep.scope_change(s, prefix + body + suffix)
    return "PASS" if delta == "PRESERVED" else delta


def baseline_span(g, s, f, op, v):
    i = next((i for i, n in enumerate(g) if n.a == f.start and n.b == f.end), None)
    if i is None:
        return None
    if op != "P":
        return i, i
    end = old.chain(s, f) if v in {"v4", "v5"} else f.end + len(old.pair(s, f) or "")
    j = next((j for j, n in enumerate(g) if n.b == end), None)
    return (i, j) if j is not None and j > i else None


def baseline_check(g, s, f, t, op, v):
    span = baseline_span(g, s, f, op, v)
    if not span or not old.prove(s, f, t, op, v):
        return "UNMAPPED"
    i, j = span
    if g[i].owner != f.subject or g[i].relation != f.rel or g[i].status != "EXPLICIT":
        return "SUBJECT_OR_RELATION"
    if op == "I" and not any(x in t and t.count(x) > s.count(x) for x in g[i].aliases):
        return "ALIAS"
    if op == "T" and v == "v1":
        return "PARTIAL_SCOPE"
    if op == "P" and v == "v1" and g[j].edges:
        return "LIST_SPLIT"
    check = dep.independent(g, i, j)
    return extra(g, i, j, op) if check == "PASS" else check


def inverse(s, t, p, g):
    """Recover literal source by removing only the planned decoration at exact offsets."""
    a, b = g[p.lo].a, g[p.hi].b
    n = g[p.seed]
    unit = s[a:b]
    if p.style in ("focus", "compact"):
        projected = (parse_focus if p.style == "focus" else parse_compact)(s, t, g, p)
        return projected is not None and projected.replace("\n", "") == s.replace(
            "\n", ""
        )
    if p.op == "I" and p.style == "block":
        head, sep, rest = t.partition("\n")
        return bool(
            sep and head == "术语索引：" + n.owner + "、" + n.aliases[0] and rest == s
        )
    if p.op == "A" and p.style == "inline":
        return t[: len(s)] == s and t[len(s) :] == "\n摘录：" + unit
    if t[:a] != s[:a] or (b < len(s) and not t.endswith(s[b:])):
        return False
    mid = t[a : len(t) - (len(s) - b)]
    if a:
        if not mid.startswith("\n"):
            return False
        mid = mid[1:]
    if b < len(s):
        if not mid.endswith("\n"):
            return False
        mid = mid[:-1]
    if p.op == "I":
        return mid == "【" + n.owner + "、" + n.aliases[0] + "】\n" + unit
    if p.op == "P":
        return (
            mid
            == (
                "【" + n.owner + "】\n"
                if p.style == "block"
                else "一、" + n.owner + "\n"
            )
            + unit
        )
    if p.op == "D":
        return (
            mid
            == ("**" + n.text + "**" if p.style == "block" else "▎" + n.text)
            + unit[len(n.text) :]
        )
    if p.op == "T":
        return mid == (
            "【限定说明】" + unit if p.style == "block" else "**" + unit + "**"
        )
    return p.op == "A" and mid == "要点摘录：" + unit


def focus(s, g, p):
    """Keep names and protected statements in the same paragraph, including aliases."""
    n = g[p.seed]
    a, b = n.a, g[p.hi].b
    unit = s[a:b]
    name = n.owner
    if p.op == "I":
        end = n.text.find(n.aliases[0], len(name))
        if end < 0:
            return None, None
        end += len(n.aliases[0])
        if n.text[end : end + 1] in ("）", ")", "”", "」"):
            end += 1
        name = n.text[:end]
    if p.op == "T":
        if not n.tags[0] or any(n.tags[h] for h in (1, 2, 3)):
            return None, None
        name = n.tags[0][0]
        if n.text.count(name) != 1 or not any(c.isdigit() for c in name):
            return None, None
    mark = "**" + name + "**"
    body = unit.replace(name, mark, 1)
    if p.op == "P":
        body = "• " + body
    if p.op == "A":
        body = "要点：" + body
    if p.op == "I":
        body = "术语：" + body
    if p.op == "D":
        body = "定义：" + body
    return s[:a] + ("\n\n" if a else "") + body + ("\n\n" if b < len(s) else "") + s[
        b:
    ], mark


def parse_focus(s, t, g, p):
    n = g[p.seed]
    a, b = n.a, g[p.hi].b
    left = s[:a] + ("\n\n" if a else "")
    right = ("\n\n" if b < len(s) else "") + s[b:]
    if not t.startswith(left) or not t.endswith(right):
        return None
    unit = t[len(left) : len(t) - len(right)]
    title = {"P": "• ", "A": "要点：", "D": "定义：", "T": "", "I": "术语："}[p.op]
    if not unit.startswith(title):
        return None
    parts = unit[len(title) :].split("**")
    if len(parts) != 3 or "".join(parts) != s[a:b] or not parts[1]:
        return None
    pre, name, _ = parts
    if p.op == "I":
        if (
            pre
            or not n.aliases
            or not name.startswith(n.owner)
            or not name.rstrip("）)”」").endswith(n.aliases[0])
            or old.enclosed(name)
        ):
            return None
    elif p.op == "T":
        if (
            not n.tags[0]
            or name != n.tags[0][0]
            or any(n.tags[h] for h in (1, 2, 3))
            or n.text.count(name) != 1
            or not any(c.isdigit() for c in name)
            or len(pre) != n.text.index(name)
        ):
            return None
    elif pre or name != n.owner:
        return None
    return left + "".join(parts) + right


def extra(g, lo, hi, op):
    """A separate check for embedded names, restrictive clauses and uncertain attribution."""
    n = g[lo]
    if n.status != "EXPLICIT" or n.relation not in old.DEFS and op == "D":
        return "PREDICATE"
    if op == "I" and (not n.aliases or any(x in n.owner for x in n.aliases)):
        return "ALIAS"
    if op == "T" and not any(n.tags[:4]):
        return "NO_LIMIT"
    if op == "P" and hi == lo:
        return "NO_PAIR"
    if op == "A" and hi - lo > 2:
        return "LONG_EXTRACT"
    if re.search(
        r"(?:或|以及|并且|拥有|还有|仍然|包括|主要|由于|其中|一共|已经|之一|可以|实际|作为|共有|之所以|最早|同时|也是|分别|以及|至今|因为|目前|最为)",
        n.owner,
    ):
        return "WEAK_SUBJECT"
    if re.search(r"如果|除非|一旦|只要|只有", n.text) and not re.search(
        r"则|才|便|即可|就|方能|否则", n.text
    ):
        return "UNPAIRED_CONDITION"
    if any(
        x.status == "LINKED"
        and re.search("此次|后者|前者|这些|之一|二者|他们|它们|她们", x.text)
        for x in g[lo : hi + 1]
    ):
        return "COMPETING_REFERENTS"
    others = {x.owner for x in g if x.owner and x.owner != n.owner}
    if any(
        y in x.text
        for x in g[lo : hi + 1]
        for y in others
        if y not in n.owner and y not in n.aliases
    ):
        return "EMBEDDED_ENTITY"
    if any(
        re.search(
            r"仅限|除外|例外|另有|除非|前述|上述|附注|更正|勘误|失效|撤销", x.text
        )
        and (not x.owner or x.owner == n.owner)
        for x in g[hi + 1 : hi + 3]
    ):
        return "EXTERNAL_LIMIT"
    return "PASS"


def compact(s, g, p):
    """Alternative with no descriptive label. Keep evidence and its owner together."""
    n = g[p.seed]
    a, b = n.a, g[p.hi].b
    unit = s[a:b]
    if p.op == "A":
        if a == 0:
            return None, None
        mark = "摘录\n" + unit
        return mark + "\n\n" + s, mark
    if p.op == "P":
        mark = "**" + n.owner + "**"
        body = mark + unit[len(n.owner) :]
    elif p.op == "I":
        if n.text.count(n.aliases[0]) != 1:
            return None, None
        mark = "**" + n.aliases[0] + "**"
        body = unit.replace(n.aliases[0], mark, 1)
    else:
        item = n.text if p.op == "D" else unit
        mark = "**" + item[:-1] + "**"
        body = mark + unit[len(item) - 1 :]
    return s[:a] + ("\n\n" if a else "") + body + ("\n\n" if b < len(s) else "") + s[
        b:
    ], mark


def parse_compact(s, t, g, p):
    n = g[p.seed]
    a, b = n.a, g[p.hi].b
    unit = s[a:b]
    if p.op == "A":
        if (
            not a
            or not t.startswith("摘录\n")
            or not t.endswith("\n\n" + s)
            or t[3 : -len(s) - 2] != unit
        ):
            return None
        return s
    prefix = s[:a] + ("\n\n" if a else "")
    suffix = ("\n\n" if b < len(s) else "") + s[b:]
    if not t.startswith(prefix) or not t.endswith(suffix):
        return None
    middle = t[len(prefix) : len(t) - len(suffix)]
    parts = middle.split("**")
    if len(parts) != 3 or "".join(parts) != unit:
        return None
    left, emphasis, right = parts
    if p.op == "I":
        if (
            not n.aliases
            or emphasis != n.aliases[0]
            or unit.count(emphasis) != 1
            or not left.startswith(n.owner)
        ):
            return None
    elif p.op == "P":
        if left or emphasis != n.owner:
            return None
    else:
        expected = n.text if p.op == "D" else unit
        if left or emphasis + "。" != expected or not right.startswith("。"):
            return None
    return prefix + unit + suffix
