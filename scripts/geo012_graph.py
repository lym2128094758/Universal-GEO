"""Offline sentence evidence graph. A resolved edge is a lexical hypothesis only."""

import re
from collections import defaultdict
from dataclasses import dataclass

from scripts import geo011_ops as prior

SENT = re.compile(r"[^。！？!?\r\n]+[。！？!?]?")
REF = re.compile(
    r"^(?:他们|她们|它们|他|她|它|其(?!他|实)|该|此(?!外)|这|上述|前者|后者|当时|随后|因此|同时|但|然而|不过|其中|此外|于是|后来|否则|从而|并且|并于|亦于|于每(?:周|月|年)|于\d{3,4}年|现任|曾任|由此|也|则)"
)
CONDITION = re.compile(
    r"只有|如果|若非|若|除非|一旦|只要|否则|当.{1,14}时|前提|条件|方可|才可|才会|适用|例外|除外"
)
NEG = re.compile(r"不再|并非|未曾|不得|禁止|从未|没有|不|无|非|未|否认")
RANGE = re.compile(
    r"仅限|仅|限于|只适用|以上|以下|至少|最多|全部|所有|部分|约|范围|至多|可能|除外|据称|必须|通常"
)
DATES = re.compile(
    r"(?:截至|自|于|在)?(?:公元前)?\d{3,4}年(?:\d{1,2}月(?:\d{1,2}日)?)?|目前|曾经|当时|曾任|现任|此前|后来|原为|期间|至今|现为|过去|现已|曾于|曾(?=是|为|有|任|在)|原(?=是|有)"
)
QTY = re.compile(r"\d+(?:[.,]\d+)*(?:%|％|年|月|日|万|亿|元|人|次|家|公里|米)?")
TAGS = (DATES, NEG, CONDITION, RANGE, QTY)
NAME = re.compile(
    r"^(《[^《》]{1,24}》|[A-Za-z0-9\u3400-\u9fff·]{2,20}?)(?:（([^（）]{1,48})）|\(([^()]{1,48})\))?[，,]?(?:于?\d{3,4}年(?:\d{1,2}月)?|目前|曾经|原|现|曾)?(?:仅限|并非|不得|未|不|没有|仅)?(位于|位於|成立于|建于|创立于|创办于|出生于|包括|属于|拥有|获得|担任|简称|又称|亦称|指的是|是|为|指|提供|开设|建成|发行|出版|开放|占地|有|设立|成立|改名为|改为|负责|支持|由)(.+)"
)
AKA = re.compile(
    r"(?:又称|亦称|简称|别称|又名)[“「]?([A-Za-z0-9\u3400-\u9fff·]{2,16})(?=[”」，。、；）])"
)
PAIR = re.compile(
    r"(?:和|与|以及|、|及|同)(?:[^，。；]{1,16})(?:共同|分别|均|都|两|是|为|位于|参加|合作|成立|出席)"
)
FALSE = re.compile(
    r"数据|依据|证据|占据|工具书|据点|据悉|不断|不同|不少|不久|不但|不论|所有权|条件反射"
)
MIX = re.compile(r"同名|另一个|另一位|前者|后者|分别|二者|两者|另指|也指")
UNSAFE = re.compile(
    r"^(?:由|在|被|因|从|据|历史上|于|现|曾|当|目前|自|若|如果|只有|除非|只要|原来|后来|\d+年)|(?:不|并非|未|还|仅|且|但|约|的|已|曾|年|月|日|可能|不再|实际上|后来|没有)$"
)


@dataclass(frozen=True)
class Node:
    a: int
    b: int
    text: str
    owner: str
    relation: str
    obj: str
    aliases: tuple
    tags: tuple
    status: str
    edges: tuple
    cues: tuple

    @property
    def signature(self):
        return (
            self.owner,
            self.relation,
            self.obj,
            self.tags,
            self.status,
            self.edges,
            self.cues,
        )


def lexical(text):
    match = NAME.fullmatch(text)
    if (
        not match
        or UNSAFE.search(match[1])
        or REF.match(text)
        or not re.search(r"[A-Za-z\u3400-\u9fff]", match[1])
    ):
        return "", "", "", ()
    name, cn, en, rel, obj = match.groups()
    aliases = AKA.findall(text)
    paren = cn or en
    if (
        paren
        and re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,46}|[\u3400-\u9fff]{2,10}", paren)
        and not any(p.search(paren) for p in TAGS)
    ):
        aliases.append(paren)
    return name, rel, obj, tuple(dict.fromkeys(x for x in aliases if x != name))


def graph(s):
    raw = []
    names = defaultdict(set)
    meanings = defaultdict(set)
    for m in SENT.finditer(s):
        t = m[0].strip()
        if not t:
            continue
        a = m.start() + len(m[0]) - len(m[0].lstrip())
        owner, rel, obj, aliases = lexical(t)
        if owner:
            for alias in aliases:
                names[alias].add(owner)
            if rel in {"是", "指", "指的是"}:
                meanings[owner].add(obj)
        raw.append((a, t, owner, rel, obj, aliases))
    result = []
    for i, (a, t, owner, rel, obj, aliases) in enumerate(raw):
        edges = set()
        cues = []
        ref = REF.match(t)
        tags = tuple(tuple(x[0] for x in p.finditer(t)) for p in TAGS)
        if (
            MIX.search(t)
            or PAIR.search(t)
            or len(names[owner]) > 1
            or len(meanings[owner]) > 1
            or any(len(names[x]) > 1 for x in aliases)
        ):
            status = "AMBIGUOUS"
        elif ref:
            cues.append("REFERENCE")
            prev = result[max(0, i - 2) : i]
            choices = {n.owner for n in prev if n.owner}
            if not prev or not choices:
                status = "UNKNOWN"
            elif (
                len(choices) > 1
                or any(n.status == "AMBIGUOUS" for n in prev)
                or ref[0] in ("他们", "她们", "它们")
            ):
                status = "AMBIGUOUS"
            elif prev[-1].owner and prev[-1].status in ("EXPLICIT", "ALIAS", "LINKED"):
                owner = prev[-1].owner
                status = "LINKED"
            else:
                status = "UNKNOWN"
            if i:
                edges.add(i - 1)
        elif owner:
            status = "EXPLICIT"
            if names[owner]:
                matches = [j for j, n in enumerate(result) if owner in n.aliases]
                if matches and len(names[owner]) == 1 and not meanings.get(owner):
                    edges.add(matches[-1])
                    owner = result[matches[-1]].owner
                    status = "ALIAS"
                    cues.append("ALIAS")
                else:
                    status = "AMBIGUOUS"
        else:
            status = "UNKNOWN"
        if i and (
            re.match("^(?:则|那么|才|方可|否则|但|例外|仅限|除外|期间|此后)", t)
            or re.match("^(?:如果|若|只有|除非|只要|一旦)", result[-1].text)
            and not re.search("则|便|才|否则|，", result[-1].text)
        ):
            edges.add(i - 1)
            cues.append("SCOPE")
        if (
            i
            and re.match(r"^(?:\d{3,4}年|于|自|曾|当时|随后|后来|目前|现为|期间)", t)
            and not owner
        ):
            edges.add(i - 1)
            cues.append("TIME")
        if (
            i
            and status == "UNKNOWN"
            and not edges
            and re.match(
                r"^(?:主要|原为|分为|拥有|又称|总计|包括|由|曾|并|于|以|现|亦|是|为|共|设有|属于|成立|位于|建于|被)",
                t,
            )
        ):
            edges.add(i - 1)
            cues.append("ELLIPSIS")
        if i and status == "AMBIGUOUS" and (ref or MIX.match(t)):
            edges.update(range(max(0, i - 2), i))
            cues.append("MULTIPLE")
        result.append(
            Node(
                a,
                a + len(t),
                t,
                owner,
                rel,
                obj,
                aliases,
                tags,
                status,
                tuple(sorted(edges)),
                tuple(cues),
            )
        )
    return tuple(result)


def closure(nodes, lo, hi):
    """Smallest contiguous interval closed under both ends of detected edges."""
    if not 0 <= lo <= hi < len(nodes):
        raise ValueError("span")
    while True:
        old = (lo, hi)
        for i, n in enumerate(nodes):
            for j in n.edges:
                if lo <= i <= hi or lo <= j <= hi:
                    lo, hi = min(lo, j), max(hi, i)
        if old == (lo, hi):
            return old


def crossing(nodes, lo, hi):
    return {
        (i, j)
        for i, n in enumerate(nodes)
        for j in n.edges
        if (lo <= i <= hi) != (lo <= j <= hi)
    }


def scope_change(before, after):
    """Compare observed sentences after removal of independently checked decoration."""
    lhs = graph(before)
    rhs = graph(after)
    if len(lhs) != len(rhs):
        return "SENTENCE_COUNT"
    for x, y in zip(lhs, rhs, strict=True):
        if x.tags != y.tags:
            return "QUALIFIER_OR_VALUE"
        if x.signature != y.signature or x.aliases != y.aliases:
            return "ATTRIBUTION_OR_RELATION"
        if x.text != y.text:
            return "TEXT_DRIFT"
    for i, n in enumerate(lhs):
        for j in n.edges:
            if ("\n" in after[rhs[j].b : rhs[i].a]) and "\n" not in before[
                lhs[j].b : n.a
            ]:
                return "BROKEN_EDGE"
    return "PRESERVED"


def independent(nodes, lo, hi):
    group = nodes[lo : hi + 1]
    if crossing(nodes, lo, hi):
        return "OPEN_EDGE"
    if any(n.status == "AMBIGUOUS" for n in group):
        return "AMBIGUOUS"
    if any(n.status == "UNKNOWN" or not n.owner for n in group):
        return "UNKNOWN"
    if len({n.owner for n in group}) != 1:
        return "MULTIPLE_OWNERS"
    if any(prior.enclosed(n.text) or not n.text.endswith("。") for n in group):
        return "BOUNDARY"
    return "PASS"
