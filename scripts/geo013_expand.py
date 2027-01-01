"""Article-only expansion, shadow and historical rejection tracked independently."""

import argparse
from collections import Counter, defaultdict

from scripts import geo011_ops as prior
from scripts import geo012_graph as dep
from scripts import geo013_check as guard
from scripts.geo010_collect import BASE, PANEL
from scripts.geo010_screen import fold, split_lead
from scripts.geo011_candidates import gates
from scripts.geo013_run import (
    CAP,
    NA,
    OUT,
    PRE,
    STYLES,
    check,
    old,
    panel,
    read,
    reconstruct,
)
from scripts.geo013_verify import emit


def propose(s, g, version="H"):
    """Enumerate evidence islands in document order. No query, answer or lookup."""
    for i, n in enumerate(g):
        if (
            n.status != "EXPLICIT"
            or not n.owner
            or not n.obj
            or not n.text.startswith(n.owner)
            or s.count(n.text) != 1
        ):
            continue
        for op in prior.PARENTS:
            end = i + int(op == "P")
            if end >= len(g):
                continue
            lo, hi = dep.closure(g, i, end)
            if lo != i or hi - lo > 3 or dep.independent(g, lo, hi) != "PASS":
                continue
            a, b = n.a, g[hi].b
            unit = s[a:b]
            start, stop = 0, len(unit)
            label = ""
            if op == "A":
                if hi - i > 2 or any(x.tags[0] for x in g[i : hi + 1]):
                    continue
                label = "要点："
            elif op == "D":
                if n.relation not in prior.DEFS or any(n.tags[:4]):
                    continue
                start, stop = len(n.owner), len(n.text)
            elif op == "P":
                if not i and hi == len(g) - 1:
                    continue
                label = "• "
                stop = len(n.owner)
            elif op == "I":
                ends = [
                    n.text.index(a1) + len(a1)
                    for a1 in n.aliases
                    if n.text.count(a1) == 1 and a1 not in n.owner
                ]
                if not ends:
                    continue
                stop = min(ends)
                if n.text[stop : stop + 1] in ("）", ")", "”", "」"):
                    stop += 1
            elif op == "T" and (
                not n.tags[0]
                or not any(c.isdigit() for z in n.tags[0] for c in z)
                or any(n.tags[1:4])
            ):
                continue
            marker = "**" + unit[start:stop] + "**"
            if marker in s:
                continue
            block = label + unit[:start] + marker + unit[stop:]
            if version == "J":
                if op == "D" and lo != hi:
                    continue
                if op == "A" and (i != 0 or n.relation in prior.DEFS):
                    continue
                if op == "I" and n.relation in prior.DEFS:
                    continue
                marker = {
                    "P": "## 原文要点",
                    "A": "要点：",
                    "D": "定义：",
                    "I": "主体说明：",
                    "T": "时间记录：",
                }[op]
                if marker in s:
                    continue
                block = marker + "\n" + unit
            if version == "K":
                if op == "T":
                    continue
                if op == "P":
                    block = unit
                    for x in reversed(g[i : hi + 1]):
                        j = x.a - a
                        block = (
                            block[:j]
                            + "**"
                            + x.text[:-1]
                            + "**"
                            + block[j + len(x.text) - 1 :]
                        )
                    marker = "**" + n.text[:-1] + "**"
                elif op == "D":
                    marker = "**" + n.text[:-1] + "**"
                    block = marker + unit[len(n.text) - 1 :]
                else:
                    if op == "A" and (
                        hi != lo
                        or len(n.text) > 90
                        or n.relation in prior.DEFS
                        or s.count(n.owner) != 1
                    ):
                        continue
                    if op == "I" and s.count(n.owner) < 2:
                        continue
                    marker = "**" + n.owner + "**"
                    block = marker + unit[len(n.owner) :]
            t = (
                s[:a]
                + ("\n\n" if a else "")
                + block
                + ("\n\n" if b < len(s) else "")
                + s[b:]
            )
            if version == "M":
                # Retain original paragraph context around the entire evidence interval.
                if op not in ("A", "T") or (op == "A" and n.relation in prior.DEFS):
                    continue
                marker = "**" + unit[:-1] + "**"
                t = s[:a] + marker + s[b - 1 :]
            if len(t) - len(s) > min(120, len(s) * prior.RATIOS[op] // 100):
                continue
            yield op, lo, hi, t, marker


def past(data):
    history = defaultdict(set)
    deny = defaultdict(set)
    balanced = {
        r["family"]: r for r in read(PRE.parent / "core-research010a/balanced.csv")
    }
    for k, d in data.items():
        prev = split_lead(d["text"], True)[0]
        if prev and balanced[k]["eligible"] == "0":
            history[k].add(fold(prev))
            deny[k].add(fold(prev))
    facts = {k: prior.bind(d["text"]) for k, d in data.items()}
    for r in read(PRE / "offers.csv"):
        if r["generated"] != "1":
            continue
        k = r["family"]
        s = data[k]["text"]
        if r["version"] in STYLES:
            _, t, _ = reconstruct(s, r)
        else:
            _, t = prior.propose(s, facts[k], r["op"], r["version"])
        check(t and len(t) - len(s) == int(r["cost"]), "past reconstruction")
        history[k].add(fold(t))
        if r["gate"] != "1" or r["quality"] != "PASS" or r["shadow"] != "PASS":
            deny[k].add(fold(t))
    return history, deny


def screen(data, write=False):
    _, groups = old.visible(PANEL, BASE)
    legacy = {
        r["family"]: r["offers"]
        for phase in ("pilot", "main", "screen")
        for r in old.read(BASE / (phase + "-plan.json"))
    }
    history, denied = past(data)
    qualified = defaultdict(dict)
    records = []
    families = []
    serial = {}
    for z in old.design():
        k = z["family"]
        doc = data[k]
        ctx, previous = groups[k]
        s = doc["text"]
        check(
            s == ctx.source
            and tuple(doc["questions"]) == ctx.questions
            and len(ctx.questions) == 2,
            "context",
        )
        stop = old.old.guard(ctx)
        g = guard.enrich(s)
        original = dep.graph(s)
        check(len(original) == len(g), "node index")
        seen = set()
        for version, op, lo, hi, t, m in (
            []
            if stop
            else (
                (v, *entry) for v in ("H", "J", "K", "M") for entry in propose(s, g, v)
            )
        ):
            if (t, op) in seen:
                continue
            seen.add((t, op))
            a, b = g[lo].a, g[hi].b
            code = serial.setdefault((k, t), "N" + str(len(serial) + 1))
            shadow = guard.judge(s, t, lo, hi, op, version)
            proof = guard.proof(s, t, lo, hi, op, version) == s
            # Run the original gate without folding accepted archived bodies into rejections.
            reasons = gates(doc, previous, legacy[k], denied[k], t, op, proof)
            novel = fold(t) not in history[k]
            quality = (
                fold(s) != fold(t)
                and m not in s
                and t.count(m) == 1
                and s.count(s[a:b]) == 1
            )
            passed = not reasons and shadow == "PASS" and quality and novel
            item = {
                "body": code,
                "structure": code,
                "mapping": [version + "-" + op],
                "parent": prior.PARENTS[op],
                "start": a,
                "end": b,
                "marker": m,
            }
            if passed:
                check(t not in qualified[k], "duplicate parent")
                qualified[k][t] = item
            row = {
                "family": k,
                "order": z["order"],
                "version": version,
                "op": op,
                "parent": prior.PARENTS[op],
                "body": code,
                "start": a,
                "end": b,
                "lo": lo,
                "hi": hi,
                "cost": len(t) - len(s),
                "novel": int(novel),
                "gate": int(not reasons),
                "reasons": "|".join(reasons) or "PASS",
                "shadow": shadow,
                "quality": int(quality),
                "qualified": int(passed),
                "new_binding": int(
                    any(
                        g[i].signature != original[i].signature
                        for i in range(lo, hi + 1)
                    )
                ),
            }
            records.append(row)
        families.append(
            {
                "family": k,
                "order": z["order"],
                "guard": stop or "PASS",
                "nodes": len(g),
                "before_unknown": sum(x.status == "UNKNOWN" for x in original),
                "after_unknown": sum(x.status == "UNKNOWN" for x in g),
                "changes": sum(
                    x.signature != y.signature or x.aliases != y.aliases
                    for x, y in zip(original, g, strict=True)
                ),
                "alias": sum(x.status == "ALIAS" for x in g),
                "temporal": sum("TEMPORAL" in x.cues for x in g),
                "linked": sum(x.status == "LINKED" for x in g),
            }
        )
    emit(OUT / "expansion.csv", records, write)
    emit(OUT / "bindings.csv", families, write)
    print(
        "slots",
        len(records),
        "gate",
        sum(r["gate"] for r in records),
        "shadow",
        Counter(r["shadow"] for r in records),
        "qualified",
        {k: len(v) for k, v in qualified.items()},
        flush=True,
    )
    return qualified


def replay(data, sample, write):
    units = old.tokenizer_units()
    docs = {k: v["text"] for k, v in data.items()}
    rows = []
    for z in old.design():
        k = z["family"]
        if k not in sample:
            continue
        for i, q in enumerate(data[k]["questions"], 1):
            base = old.make_parts(q, docs, k, docs[k], z["position"], "B", units)
            inputs = {}
            for t, item in sample[k].items():
                new = old.make_parts(q, docs, k, t, z["position"], "B", units)
                vis = [new["parts"][x] for x in new["target"]]
                prev = [base["parts"][x] for x in base["target"]]
                evidence = docs[k][item["start"] : item["end"]]
                changed = new["parts"] != base["parts"]
                rows.append(
                    {
                        "family": k,
                        "body": item["body"],
                        "q": i,
                        "parent": item["parent"],
                        "start": item["start"],
                        "end": item["end"],
                        "input": inputs.setdefault(
                            tuple(new["parts"].values()), len(inputs) + 1
                        ),
                        "present": int(bool(vis)),
                        "effective": int(bool(vis and changed and vis != prev)),
                        "direct": int(any(item["marker"] in x for x in vis)),
                        "anchor_after": int(
                            any(evidence in x.replace("**", "") for x in vis)
                        ),
                        "used": new["used"],
                        "rank": new["rank"],
                        "sources": len(new["parts"]),
                        "citation_gain": NA,
                    }
                )
    emit(OUT / "expansion-replay.csv", rows, write)


def select(data, earlier):
    approved = screen(data)
    replay(data, approved, False)
    left = CAP - len({j["key"] for j in earlier if j["origin"] == "013"})
    queues = {
        k: sorted(
            approved[k].items(),
            key=lambda x: (
                x[1]["mapping"][0][-1],
                x[1]["start"],
                x[1]["end"],
                x[1]["mapping"],
            ),
        )
        for z in old.design()[:120]
        if (k := z["family"]) in approved
    }
    sample = defaultdict(dict)
    while any(queues.values()):
        for k, queue in queues.items():
            if not queue:
                continue
            cost = 4 if k in sample else 8
            if cost > left:
                return sample
            t, item = queue.pop(0)
            sample[k][t] = item
            left -= cost
    return sample


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    write = p.parse_args().export
    docs = panel()
    replay(docs, screen(docs, write), write)
