"""Offline supplementary checks. No production permission, generator or model calls."""

import re
from collections import Counter, defaultdict
from dataclasses import replace

from geo.studio import bt5_safety as safety
from scripts import geo011_ops as prior
from scripts import geo012_graph as dep
from scripts.geo012_ops import extra

EXPANDED = re.compile(
    r"^(《[^《》]{1,26}》|[A-Za-z\u3400-\u9fff·]{2,14}?)(?:（([^（）]{1,44})）|\(([^()]{1,44})\))?[，,]?(?:于|在|自)?(?:\d{3,4}年(?:\d{1,2}月(?:\d{1,2}日)?)?)?(坐落于|隶属于|始建于|原名|成立于|诞生于|建成于|创建于|开通于|位于|属于|是一座|是一所|是一种|是一部|是|为|成为|担任|获得|创立于|出版于|出生于|创办|开办|开通|分为|包含|设有|采用|发行|建立|建于|举行|创作|开播|推出|开始)(.+。)$"
)
BRIDGE = re.compile(
    r"^(?:于|自|在)?(?:\d{3,4}年(?:\d{1,2}月(?:\d{1,2}日)?)?|次年|同年|翌年|后来|随后|当年|此后|其后|目前)[，,]?(?:又|曾|正式|再度|改为|开始|成为|获得|担任|参加|成立|建成|开通|迁至|更名为|出版|发行|由|被|于每|每|设立|推出|改名|改建|启用|停止|完成|加入|开播|播出)"
)
BRIEF = re.compile(
    r"(?:简称|又称|亦称|原名|别名|又名)[为：:]?[「“《]?([A-Za-z\u3400-\u9fff·]{2,12})(?=[》」”，,、。；）])"
)
UNSAFE = re.compile(
    r"^(?:而|因|据|其|另|本|当|曾|他|她|它|该|这|从|在|于|随|由|作为|目前|后来|此前|同时|若|如|自|为|随着|此外|其中|虽然)|以及|同时|分别|可能|已经|主要|其中|一个|之一|没有|仍然|曾经|并非|仅限|就是|包括|拥有|[的和与及或不也被将已仅共均较最原现年曾是有为又]$"
)


def enrich(s):
    nodes = list(dep.graph(s))
    names = defaultdict(set)
    for i, n in enumerate(nodes):
        m = EXPANDED.fullmatch(n.text)
        if (
            m
            and n.status == "UNKNOWN"
            and not n.edges
            and not (
                UNSAFE.search(m[1])
                or dep.UNSAFE.search(m[1])
                or dep.PAIR.search(n.text)
                or dep.MIX.search(n.text)
            )
        ):
            n = replace(
                n,
                owner=m[1],
                relation=m[4],
                obj=m[5],
                status="EXPLICIT",
                cues=("PREDICATE",),
            )
        if n.status == "EXPLICIT":
            aliases = list(n.aliases) + BRIEF.findall(n.text)
            if m and m[1] == n.owner and (m[2] or m[3]):
                term = m[2] or m[3]
                if re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,39}", term):
                    aliases.append(term)
            n = replace(
                n, aliases=tuple(dict.fromkeys(a for a in aliases if a != n.owner))
            )
            for a in n.aliases:
                names[a].add(n.owner)
        nodes[i] = n
    for i, n in enumerate(nodes):
        if n.status == "AMBIGUOUS":
            continue
        prior_nodes = nodes[max(0, i - 2) : i]
        owners = {u.owner for u in prior_nodes if u.owner}
        if any(len(names[a]) > 1 for a in (*n.aliases, n.owner)):
            n = replace(n, status="AMBIGUOUS")
        elif n.owner in names and names[n.owner] and n.status == "EXPLICIT":
            js = [j for j, x in enumerate(nodes[:i]) if n.owner in x.aliases]
            if (
                js
                and n.relation not in prior.DEFS
                and nodes[js[-1]].status == "EXPLICIT"
            ):
                n = replace(
                    n,
                    owner=nodes[js[-1]].owner,
                    status="ALIAS",
                    edges=tuple(sorted(set(n.edges) | {js[-1]})),
                    cues=n.cues + ("ALIAS",),
                )
            else:
                n = replace(n, status="AMBIGUOUS")
        elif (
            i
            and (
                BRIDGE.match(n.text)
                or re.match(r"^(?:同年|翌年|次年|当年|此后|其后)", n.text)
            )
            and not n.owner
        ):
            n = replace(
                n,
                edges=tuple(sorted(set(n.edges) | {i - 1})),
                cues=n.cues + ("TEMPORAL",),
            )
            if (
                BRIDGE.match(n.text)
                and len(owners) == 1
                and nodes[i - 1].status in {"EXPLICIT", "ALIAS", "LINKED"}
                and not any(z.status == "AMBIGUOUS" for z in prior_nodes)
                and not dep.PAIR.search(n.text)
                and not dep.MIX.search(n.text)
            ):
                n = replace(n, owner=nodes[i - 1].owner, status="LINKED")
        elif (
            i
            and n.status == "UNKNOWN"
            and re.match(
                r"^(?:该校|该剧|该片|该书|该站|该公司|其后|该市|该队|此书|它)(?:于|在|是|为|有|曾|共|由|位于|成立|拥有|获得|提供|设有)",
                n.text,
            )
            and len(owners) == 1
            and nodes[i - 1].status == "EXPLICIT"
            and not dep.MIX.search(n.text)
        ):
            n = replace(
                n,
                owner=nodes[i - 1].owner,
                status="LINKED",
                edges=(i - 1,),
                cues=n.cues + ("REFERENCE",),
            )
        nodes[i] = n
    return tuple(nodes)


def closed(g, lo, hi, op):
    if not 0 <= lo <= hi < len(g):
        return "RANGE"
    x = dep.independent(g, lo, hi)
    if x != "PASS":
        return x
    n = g[lo]
    if (
        not n.owner
        or not n.text.startswith(n.owner)
        or not n.obj
        or UNSAFE.search(n.owner)
        or dep.MIX.search(n.text)
    ):
        return "WEAK_OWNER"
    if any(n.owner == u.owner and u.status == "AMBIGUOUS" for u in g):
        return "COLLISION"
    if any(
        x.status == "LINKED"
        and (len(x.edges) != 1 or not x.edges or g[x.edges[0]].owner != n.owner)
        for x in g[lo : hi + 1]
    ):
        return "ANTECEDENT"
    return extra(g, lo, hi, op)


def audit(s, t, lo, hi, op, reverse):
    """Compare raw risk and source-aligned facts separately, including outside the edit."""
    g = enrich(s)
    a, b = g[lo].a, g[hi].b
    changed = safety._changed(s, t)
    risks = Counter(x["category"] for x in safety._risk_delta(s, t))

    def warnings(v):
        return Counter(safety._scope_risks(s, v, safety._changed(s, v))["dependent"])

    before, after = warnings(s), warnings(t)
    same = before & after
    outside = unknown = time = ambiguous = 0
    counts = after.copy()
    for n in g:
        if counts[n.text]:
            counts[n.text] -= 1
            outside += int(n.b <= a or n.a >= b)
            unknown += int(not n.owner)
            time += int(bool(n.tags[0] or "TIME" in n.cues or "TEMPORAL" in n.cues))
            ambiguous += int(n.status == "AMBIGUOUS")
    outside_patches = sum(int(i < a or j > b) for _, i, j, _, _ in changed["opcodes"])
    facts = reverse == s and dep.scope_change(s, reverse) == "PRESERVED"
    qualifiers = reverse is not None and all(
        p.findall(s) == p.findall(reverse) for p in dep.TAGS
    )
    closure = closed(g, lo, hi, op)
    delta = sum(n for k, n in risks.items() if k != "pre_existing")
    return {
        "persisted": same.total(),
        "new": (after - before).total(),
        "removed": (before - after).total(),
        "outside": outside,
        "owner_unknown": unknown,
        "ambiguous": ambiguous,
        "temporal": time,
        "unmapped": (+counts).total(),
        "outlying_patches": outside_patches,
        "risk_delta": delta,
        "introduced": risks["introduced"],
        "expanded": risks["expanded"],
        "unresolved": risks["unresolved"],
        "inverse": int(reverse == s),
        "relations": int(facts),
        "qualifiers": int(qualifiers),
        "closure": closure,
        "conservative": int(
            facts
            and qualifiers
            and closure == "PASS"
            and not delta
            and not outside_patches
            and not (after - before)
            and not (+counts)
        ),
        "semantic_gold": "UNKNOWN",
    }


def inverse_old(s, t, r):
    """Remove only whitelisted, coordinate-checked 012 decorations and literal copies."""
    a, b = int(r["start"]), int(r["end"])
    op, v = r["op"], r["version"]
    text = s[a:b]
    n = dep.graph(s)[int(r["lo"])]
    if op == "I" and v in ("L", "E"):
        return (
            t.partition("\n")[2]
            if t.partition("\n")[0] == "术语索引：" + n.owner + "、" + n.aliases[0]
            else None
        )
    if op == "A" and v == "R":
        return t[: -len(text) - 4] if t.endswith("\n摘录：" + text) else None
    if op == "A" and v == "G":
        return t[len(text) + 5 :] if t.startswith("摘录\n" + text + "\n\n") else None
    gap = "\n\n" if v in ("F", "G") else "\n"
    left = s[:a] + (gap if a else "")
    right = (gap if b < len(s) else "") + s[b:]
    if not t.startswith(left) or not t.endswith(right):
        return None
    mid = t[len(left) : len(t) - len(right)]
    if v == "F":
        label = {"A": "要点：", "P": "• ", "D": "定义：", "I": "术语：", "T": ""}[op]
    elif v == "G":
        label = ""
    elif op == "P":
        label = ("一、" + n.owner if v == "R" else "【" + n.owner + "】") + "\n"
    elif op == "I":
        label = "【" + n.owner + "、" + n.aliases[0] + "】\n"
    elif op == "D":
        label = "▎" if v == "R" else ""
    elif op == "T":
        label = "" if v == "R" else "【限定说明】"
    else:
        label = "要点摘录："
    if not mid.startswith(label):
        return None
    raw = mid[len(label) :]
    emph = (
        v in ("F", "G") or (op == "D" and v in ("L", "E")) or (op == "T" and v == "R")
    )
    if emph:
        parts = raw.split("**")
        if len(parts) != 3 or not parts[1]:
            return None
        raw = "".join(parts)
    return s[:a] + raw + s[b:] if raw == text else None


def paired_proof(s, t, g, lo, hi, op):
    # Verify each emphasized name at the start of its own complete sentence.
    a, b = g[lo].a, g[hi].b
    left = s[:a] + ("\n\n" if a else "")
    right = ("\n\n" if b < len(s) else "") + s[b:]
    if not t.startswith(left) or not t.endswith(right):
        return None
    mid = t[len(left) : len(t) - len(right)]
    unit = s[a:b]
    n = g[lo]
    if mid.replace("**", "") != unit or "**" in s:
        return None
    if (
        op == "I"
        and s.count(n.owner) >= 2
        and mid == "**" + n.owner + "**" + unit[len(n.owner) :]
    ):
        return s[:a] + unit + s[b:]
    if op == "P" and hi > lo:
        slices = list(re.finditer(r"\*\*([^*\r\n]+)\*\*", mid))
        if len(slices) != hi - lo + 1 or mid.count("**") != 2 * len(slices):
            return None
        for index, m in enumerate(slices):
            x = g[lo + index]
            if (
                m.start() - index * 4 != x.a - a
                or m[1] != x.text[:-1]
                or not x.text.endswith("。")
            ):
                return None
        return s[:a] + unit + s[b:]
    if (
        op == "D"
        and n.relation in prior.DEFS
        and mid == "**" + n.text[:-1] + "**" + unit[len(n.text) - 1 :]
    ):
        return s[:a] + unit + s[b:]
    if (
        op == "A"
        and hi == lo
        and len(n.text) <= 90
        and mid == "**" + n.owner + "**" + unit[len(n.owner) :]
        and n.relation not in prior.DEFS
        and s.count(n.owner) == 1
    ):
        return s[:a] + unit + s[b:]
    return None


def proof(s, t, lo, hi, op, version="H"):
    """Infer the highlight from the candidate and verify its independent lexical role."""
    g = enrich(s)
    if not 0 <= lo <= hi < len(g):
        return None
    n = g[lo]
    a, b = n.a, g[hi].b
    if version == "M":
        if op not in ("A", "T") or (op == "A" and n.relation in prior.DEFS):
            return None
        if not t.startswith(s[:a]) or not t.endswith(s[b:]):
            return None
        mid = t[a : len(t) - (len(s) - b)]
        if mid.split("**") != ["", s[a : b - 1], "。"] or s[b - 1] != "。":
            return None
        return t[:a] + mid[2:-3] + t[b + 3 :]
    left = s[:a] + ("\n\n" if a else "")
    right = ("\n\n" if b < len(s) else "") + s[b:]
    if not t.startswith(left) or not t.endswith(right):
        return None
    if version == "K":
        return paired_proof(s, t, g, lo, hi, op)
    raw = t[len(left) : len(t) - len(right)]
    if version == "J" and "**" not in raw:
        head, sep, unit = raw.partition("\n")
        names = {
            "A": "要点：",
            "P": "## 原文要点",
            "D": "定义：",
            "T": "时间记录：",
            "I": "主体说明：",
        }
        if not sep or head != names.get(op) or unit != s[a:b]:
            return None
        if op == "P" and (hi <= lo or any(x.owner != n.owner for x in g[lo : hi + 1])):
            return None
        if op == "I" and not n.aliases:
            return None
        if op == "T" and not n.tags[0]:
            return None
        if op == "D" and (n.relation not in prior.DEFS or hi != lo):
            return None
        return s[:a] + unit + s[b:]
    if version != "H":
        return None
    label = {"A": "要点：", "P": "• ", "I": "", "D": "", "T": ""}.get(op)
    if label is None or not raw.startswith(label):
        return None
    parts = raw[len(label) :].split("**")
    if len(parts) != 3 or not parts[1] or "".join(parts) != s[a:b]:
        return None
    before, value, after = parts
    if op == "A":
        if before or after or hi - lo > 2:
            return None
    elif op == "P":
        if (
            hi == lo
            or before
            or value != n.owner
            or any(x.owner != n.owner for x in g[lo : hi + 1])
        ):
            return None
    elif op == "D":
        if (
            n.relation not in prior.DEFS
            or before != n.owner
            or value != n.text[len(n.owner) :]
            or not value.endswith("。")
        ):
            return None
    elif op == "I":
        if (
            before
            or not n.aliases
            or not value.startswith(n.owner)
            or not any(
                value.rstrip("）)”」").endswith(z) and z != n.owner for z in n.aliases
            )
            or not n.text.startswith(value)
            or prior.enclosed(value)
        ):
            return None
    elif op == "T" and (
        not n.tags[0] or before or after or not any(c.isdigit() for c in value)
    ):
        return None
    return s[:a] + "".join(parts) + s[b:]


def judge(s, t, lo, hi, op, version="H"):
    restored = proof(s, t, lo, hi, op, version)
    if restored != s:
        return "INVERSE"
    g = enrich(s)
    end = lo + int(op == "P")
    if end >= len(g) or dep.closure(g, lo, end) != (lo, hi):
        return "OPEN_RANGE"
    verdict = closed(g, lo, hi, op)
    if verdict != "PASS":
        return verdict
    if any(x in s for x in ("**", "【来源")) or s.count(g[lo].text) != 1:
        return "NONUNIQUE"
    if op == "D" and (g[lo].tags[1] or g[lo].tags[2] or g[lo].tags[3] or g[lo].tags[0]):
        return "PARTIAL_DEFINITION"
    if op == "A" and any(x.tags[0] for x in g[lo : hi + 1]):
        return "TIME_CONTEXT"
    if op == "T" and (
        not any(c.isdigit() for x in g[lo].tags[0] for c in x) or any(g[lo].tags[1:4])
    ):
        return "TIME_CONTEXT"
    if any(dep.MIX.search(x.text) or dep.PAIR.search(x.text) for x in g[lo : hi + 1]):
        return "CROSS_OWNER"
    if dep.scope_change(s, restored) != "PRESERVED":
        return "FACT_DRIFT"
    if any(x["category"] != "pre_existing" for x in safety._risk_delta(s, t)):
        return "RISK_DELTA"
    return "PASS"
