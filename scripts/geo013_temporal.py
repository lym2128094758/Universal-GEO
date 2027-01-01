"""Post-freeze temporal repair. Additional veto only. No inference or label access."""

import re
from collections import Counter
from dataclasses import replace

from scripts import geo013_check as base
from scripts.geo013_verify import OUT, PRE, check, emit, read

TIME_PREFIX = re.compile(
    r"^(?:次年|翌年|同年|当年|此后|其后|随后|后来|目前|(?:于|在|自)?\d{3,4}年(?:\d{1,2}月(?:\d{1,2}日)?)?)[，,]?"
)
EVENT = re.compile(
    r"^(?:(?:又|曾|正式|再度|开始|陆续|逐步|已|并|即|将|才|共|先后)){0,3}(?:开通|开办|开播|成立|开始|启用|停用|停办|建成|迁至|更名|改为|加入|设立|推出|成为|改建|完成|获得|担任|参加|出版|发行|播出|建于|开放|举办|开业|关闭|拆除|撤销|提供|负责|开始|位于|由|被)"
)


def repair(nodes):
    g = list(nodes)
    for i, n in enumerate(g):
        m = TIME_PREFIX.match(n.text)
        if not m or not EVENT.match(n.text[m.end() :]):
            continue
        recent = g[max(i - 2, 0) : i]
        owners = {x.owner for x in recent if x.owner}
        conflicting = (
            len(owners) > 1
            or n.status == "AMBIGUOUS"
            or any(x.status == "AMBIGUOUS" for x in recent)
            or base.dep.PAIR.search(n.text)
            or base.dep.MIX.search(n.text)
        )
        reliable = (
            not conflicting
            and len(owners) == 1
            and recent[-1].status in {"EXPLICIT", "LINKED", "ALIAS"}
            and recent[-1].owner
        )
        owner = recent[-1].owner if reliable else ""
        status = "LINKED" if reliable else "AMBIGUOUS" if conflicting else "UNKNOWN"
        edge = set(n.edges)
        if i:
            edge.add(i - 1)
        if conflicting and i > 1:
            edge.add(i - 2)
        g[i] = replace(
            n,
            owner=owner,
            aliases=(),
            relation="",
            obj="",
            status=status,
            edges=tuple(sorted(edge)),
            cues=tuple(sorted(set(n.cues) | {"TIME_RECHECK"})),
        )
    return tuple(g)


def enrich(s):
    return repair(base.enrich(s))


def judge(s, t, lo, hi, op, version):
    result = base.judge(s, t, lo, hi, op, version)
    if result != "PASS":
        return result
    g = enrich(s)
    if base.dep.closure(g, lo, lo + int(op == "P")) != (lo, hi):
        return "OPEN_RANGE"
    return base.closed(g, lo, hi, op)


def recheck(write=False):
    from scripts.geo013_expand import propose
    from scripts.geo013_run import STYLES, panel

    data = panel()
    expansion = read(OUT / "expansion.csv")
    old = read(PRE / "offers.csv")
    rows = []
    for k, d in data.items():
        s = d["text"]
        g = base.enrich(s)
        revised = repair(g)

        def plans(graph, s=s):
            return {
                (v, op, l, h, t)
                for v in "HJKM"
                for op, l, h, t, _ in propose(s, graph, v)
            }

        before, after = plans(g), plans(revised)
        counts = Counter()
        for label, rs in (("first", old), ("second", expansion)):
            for r in rs:
                if (
                    r["family"] != k
                    or (label == "first" and r["version"] not in STYLES)
                    or r["shadow"] != "PASS"
                ):
                    continue
                lo, hi = int(r["lo"]), int(r["hi"])
                eligible = (
                    (r["gate"] == "1" and r["quality"] == "PASS")
                    if label == "first"
                    else r["qualified"] == "1"
                )
                if not eligible and label == "first" and r["gate"] == "1":
                    continue
                group = (
                    label
                    if eligible
                    else "conflict"
                    if label == "first"
                    else "other_shadow"
                )
                counts[group] += 1
                if base.closed(g, lo, hi, r["op"]) != base.closed(
                    revised, lo, hi, r["op"]
                ):
                    counts[group + "_changed"] += 1
                if eligible and label == "second":
                    t = next(
                        t
                        for v, op, a, b, t in before
                        if (v, op, a, b) == (r["version"], r["op"], lo, hi)
                    )
                    if judge(s, t, lo, hi, r["op"], r["version"]) != "PASS":
                        counts["veto"] += 1
        rows.append(
            {
                "family": k,
                "nodes_changed": sum(
                    x.signature != y.signature for x, y in zip(g, revised, strict=True)
                ),
                "lost": len(before - after),
                "added": len(after - before),
                **{
                    n: counts[n]
                    for n in (
                        "first",
                        "first_changed",
                        "conflict",
                        "conflict_changed",
                        "second",
                        "second_changed",
                        "other_shadow",
                        "other_shadow_changed",
                        "veto",
                    )
                },
            }
        )
    emit(OUT / "temporal.csv", rows, write)
    totals = {n: sum(r[n] for r in rows) for n in list(rows[0])[1:]}
    check(
        totals["conflict"] == 906 and totals["second"] == 7 and totals["first"] == 21,
        "scope",
    )
    print(totals)


if __name__ == "__main__":
    import sys

    recheck("--export" in sys.argv)
