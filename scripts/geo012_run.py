"""Restricted-panel research only. Never send a request or persist article text."""

import argparse
import csv
from collections import Counter

from geo.studio import bt5_safety as safety
from scripts import geo011_candidates as screening
from scripts import geo011_ops as prior
from scripts import geo011_replay as replay
from scripts import geo012_graph as dep
from scripts import geo012_ops as edits
from scripts.geo010_collect import BASE, PANEL, marked, old
from scripts.geo010_screen import fold, split_lead
from scripts.geo011_train import ROOT, read, require

OUT = ROOT / "core-research012"
PREV = ROOT / "core-research011"


def emit(name, rows, write):
    path = OUT / name
    if write:
        with path.open("w", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    require(read(path) == [{k: str(v) for k, v in r.items()} for r in rows], name)


def scope(s, t):
    return safety._scope_risks(s, t, safety._changed(s, t))["dependent"]


def audit(s, t, g, f, op, v):
    base = Counter(scope(s, s))
    current = Counter(scope(s, t))
    require(current, "not dependency")
    span = edits.baseline_span(g, s, f, op, v)
    hits = [i for i, n in enumerate(g) if n.text in current]
    flags = set()
    affected = set()
    cuts = set()
    cross = set()
    if span:
        lo, hi = span
        aa, bb = dep.closure(g, lo, hi)
        affected = set(range(aa, bb + 1))
        cross = dep.crossing(g, lo, hi)
        # Track actual new line/label boundaries at source sentence edges.
        if (
            op not in {"I"}
            and not (op == "A" and v in ("v1", "v3", "v5"))
            and not (op == "T" and v == "v1")
        ):
            if v in ("v2", "v3", "v5") or op == "P" or (op == "D" and v == "v1"):
                cuts.add(hi + 1)
            if lo and v != "v1":
                cuts.add(lo)
            if op == "P" and v == "v1":
                cuts.add(lo + 1)
        if op == "I" and v == "v4" and lo:
            cuts.add(lo)
        if op == "A" and v in ("v1", "v3", "v5") and cross:
            flags.add("EXTRACT_WITHOUT_CONTEXT")
    links = {(i, j) for i, n in enumerate(g) for j in n.edges}
    broken = {(i, j) for i, j in links if any(j < c <= i for c in cuts)}
    if broken:
        flags.add("BOUNDARY_SPLIT")
    if current & base:
        flags.add("EXISTING_ALERT")
    if current - base:
        flags.add("NEW_ALERT")
    for i in hits:
        n = g[i]
        if n.status == "AMBIGUOUS":
            flags.add("AMBIGUOUS")
        if n.status in ("LINKED", "ALIAS") and n.edges:
            flags.add("BOUND_REFERENCE")
        if n.status == "UNKNOWN":
            flags.add("UNKNOWN")
        if (
            dep.FALSE.search(n.text)
            and not safety._warning(dep.FALSE.sub("", n.text))
            and not safety._HEAD.match(n.text)
        ):
            flags.add("LEXICAL_SUSPECT")
        if (
            span
            and i not in affected
            and n.status == "EXPLICIT"
            and not n.edges
            and n.owner != g[span[0]].owner
            and g[span[0]].owner
            and not safety._GLOBAL.search(n.text)
            and n.owner not in s[g[span[0]].a : g[span[1]].b]
            and g[span[0]].owner not in n.text
        ):
            flags.add("DISTANT_OWNER")
    if not span or not hits:
        flags.add("UNKNOWN")
    reasons = [
        "BOUNDARY_SPLIT",
        "EXTRACT_WITHOUT_CONTEXT",
        "AMBIGUOUS",
        "BOUND_REFERENCE",
        "UNKNOWN",
        "LEXICAL_SUSPECT",
        "DISTANT_OWNER",
    ]
    primary = next((n for n in reasons if n in flags), "UNRESOLVED")
    return {
        "source_alerts": base.total(),
        "current_alerts": current.total(),
        "persisted": (base & current).total(),
        "new_alerts": (current - base).total(),
        "span_end": g[span[1]].b if span else "UNKNOWN",
        "closure_start": g[aa].a if span else "UNKNOWN",
        "closure_end": g[bb].b if span else "UNKNOWN",
        "alerts_at": "|".join(str(i) for i in hits) or "UNKNOWN",
        "cross_edges": len(cross) if span else "UNKNOWN",
        "split_edges": len(broken) if span else "UNKNOWN",
        "primary": primary,
        "signals": "|".join(sorted(flags)),
        "semantic_gold": "UNKNOWN",
    }


def execute(write=False):
    require(
        old.lock() == old.read(BASE / "frozen.json") == old.read(old.OUT / "lock.json"),
        "lock",
    )
    items, groups = old.visible(PANEL, BASE)
    docs = {d["id"]: d for d in items}
    legacy = {
        r["family"]: r["offers"]
        for phase in ("pilot", "main", "screen")
        for r in old.read(BASE / (phase + "-plan.json"))
    }
    prev = {r["family"]: r for r in read(ROOT / "core-research010a/balanced.csv")}
    original = {
        (r["family"], r["version"], r["op"]): r
        for v in prior.VERSIONS
        for r in read(PREV / f"offers_{v}.csv")
    }
    require(len(original) == 4000, "old slots")
    all_rows = []
    alerts = []
    nodes = []
    eligible = {}
    serial = {}
    structures = {}
    for z in old.design():
        k = z["family"]
        doc = docs[k]
        ctx, history = groups[k]
        s = doc["text"]
        require(
            ctx.source == s
            and tuple(doc["questions"]) == ctx.questions
            and len(ctx.questions) == 2,
            "input",
        )
        stop = old.old.guard(ctx)
        g = dep.graph(s)
        oldfacts = prior.bind(s)
        owners = {}
        for i, n in enumerate(g):
            lo, hi = dep.closure(g, i, i)
            nodes.append(
                {
                    "family": k,
                    "node": i,
                    "a": n.a,
                    "b": n.b,
                    "owner": owners.setdefault(n.owner, len(owners) + 1)
                    if n.owner
                    else "UNKNOWN",
                    "status": n.status,
                    "aliases": len(n.aliases),
                    "predicate": int(bool(n.relation)),
                    "edges": "|".join(map(str, n.edges)) or "NONE",
                    "cues": "|".join(n.cues) or "NONE",
                    "lo": lo,
                    "hi": hi,
                    **{
                        name: len(t)
                        for name, t in zip(
                            ("time", "negative", "conditional", "range", "quantity"),
                            n.tags,
                            strict=True,
                        )
                    },
                }
            )
        deny = set()
        previous = split_lead(s, True)[0]
        if previous and prev[k]["eligible"] == "0":
            deny.add(fold(previous))
        parents = {}
        cache = {}
        for v in (*prior.VERSIONS, "L", "E", "R", "F", "G"):
            for op, parent in prior.PARENTS.items():
                baseline = v in prior.VERSIONS
                f = t = p = marker = None
                shadow = "NOT_GENERATED"
                a = b = seed = hi = lo = "UNKNOWN"
                quality = "UNKNOWN"
                if baseline:
                    r = original[k, v, op]
                    if not stop:
                        f, t = prior.propose(s, oldfacts, op, v)
                    proof = bool(t and prior.prove(s, f, t, op, v))
                    if t:
                        a, b = f.start, f.end
                        span = edits.baseline_span(g, s, f, op, v)
                        if span:
                            lo, hi = span
                            seed = lo
                        shadow = edits.baseline_check(g, s, f, t, op, v)
                        quality = replay.quality(s, t, f, op, v)
                    reasons = (
                        [stop or "NO_BOUND_SPAN"]
                        if not t
                        else screening.gates(
                            doc, history, legacy[k], deny, t, op, proof
                        )
                    )
                    if t and reasons:
                        deny.add(fold(t))
                    if t and not reasons and t in parents and parents[t] != op:
                        reasons = ["DUPLICATE_PARENT"]
                    require(
                        (
                            str(int(bool(t))),
                            str(a),
                            str(b),
                            str(len(t) - len(s) if t else 0),
                            str(int(proof)),
                            "|".join(reasons) or "PASS",
                        )
                        == tuple(
                            r[n]
                            for n in (
                                "generated",
                                "start",
                                "end",
                                "cost",
                                "proved",
                                "all",
                            )
                        ),
                        "011 drift",
                    )
                else:
                    if not stop:
                        p, t, marker = edits.propose(
                            s,
                            g,
                            op,
                            v != "L",
                            {"R": "inline", "F": "focus", "G": "compact"}.get(
                                v, "block"
                            ),
                        )
                    if t:
                        seed, lo, hi = p.seed, p.lo, p.hi
                        a, b = g[lo].a, g[hi].b
                        shadow = edits.verify(s, t, p)
                        quality = "PASS" if fold(t) != fold(s) else "LAYOUT_ONLY"
                        # Independent reversible edit check before the unchanged 011 gate.
                        proof = edits.inverse(s, t, p, g)
                        cache_key = (op, t, proof)
                        if cache_key not in cache:
                            cache[cache_key] = screening.gates(
                                doc, history, legacy[k], deny, t, op, proof
                            )
                        reasons = cache[cache_key]
                        if not reasons and t in parents and parents[t] != op:
                            reasons = ["DUPLICATE_PARENT"]
                    else:
                        reasons = [stop or "NO_SAFE_SPAN"]
                code = (
                    serial.setdefault((k, t), "C" + str(len(serial) + 1))
                    if t
                    else "NONE"
                )
                if not reasons:
                    parents[t] = op
                # F-A, F-D and F-P can differ solely by the prefix. Keep one structural class.
                structural = (k, a, b, marker) if v == "F" and op in "PAD" else (k, t)
                structure = (
                    structures.setdefault(structural, "S" + str(len(structures) + 1))
                    if t
                    else "NONE"
                )
                row = {
                    "family": k,
                    "order": z["order"],
                    "version": v,
                    "op": op,
                    "parent": parent,
                    "body": code,
                    "structure": structure,
                    "start": a,
                    "end": b,
                    "seed": seed,
                    "lo": lo,
                    "hi": hi,
                    "generated": int(bool(t)),
                    "gate": int(not reasons),
                    "reasons": "|".join(reasons) or "PASS",
                    "quality": quality,
                    "shadow": shadow,
                    "cost": len(t) - len(s) if t else 0,
                }
                all_rows.append(row)
                if baseline and reasons == ["DEPENDENCY"]:
                    alerts.append({**row, **audit(s, t, g, f, op, v)})
                if not reasons and quality == "PASS":
                    eligible[k, v, op] = (
                        t,
                        f,
                        marker,
                        s[g[lo].a : g[hi].b] if lo != "UNKNOWN" else f.sentence,
                    )
        if z["order"] % 40 == 0:
            print("screen", z["order"], flush=True)
    for name, data in (("graph", nodes), ("offers", all_rows), ("audit", alerts)):
        emit(name + ".csv", data, write)
    for v in (*prior.VERSIONS, "L", "E", "R", "F", "G"):
        rs = [r for r in all_rows if r["version"] == v]
        print(
            v,
            sum(r["generated"] for r in rs),
            Counter(r["op"] for r in rs if r["gate"]),
            Counter(r["shadow"] for r in rs),
            flush=True,
        )
    return docs, eligible, all_rows


def retrieval(docs, eligible, rows, write=False):
    from scripts.geo010b_run import blocks

    text = {k: d["text"] for k, d in docs.items()}
    require(len(set(text.values())) == 160, "panel")
    units = old.tokenizer_units()
    pool = blocks(text, units)
    key = {
        (r["family"], int(r["q"])): r["request"]
        for r in read(ROOT / "core-research010b/scores.csv")
        if r["arm"] == "B"
    }
    controls = {(r["family"], int(r["q"])): r for r in read(PREV / "baseline.csv")}
    pairs = []
    alias = {}

    def token(kind, obj):
        return alias.setdefault((kind, obj), kind + str(len(alias) + 1))

    def observe(q, z):
        require(z and 0 < z["used"] <= 256 and 1 <= len(z["parts"]) <= 5, "budget")
        prompt, spec = marked(q, z["parts"])
        req = old.fingerprint(spec)
        visible = tuple(z["parts"][i] for i in z["target"])
        return (
            {
                "input": token("X", (req, prompt)),
                "target": token("T", visible),
                "present": int(bool(visible)),
                "rank": z["rank"],
                "used": z["used"],
                "sources": len(z["parts"]),
            },
            visible,
            req,
        )

    original = []
    prev = {
        (r["family"], r["version"], r["op"], int(r["q"])): r
        for r in read(PREV / "matrix.csv")
        if r["arm"] == "B" and r["quality"] == "PASS"
    }
    for z in old.design():
        k = z["family"]
        plans = [
            r
            for r in rows
            if r["family"] == k and (k, r["version"], r["op"]) in eligible
        ]
        for i, q in enumerate(docs[k]["questions"], 1):
            before, orig, req = observe(q, replay.natural(q, k, pool, units))
            require(
                all(
                    str(before[n]) == controls[k, i][n]
                    for n in ("present", "rank", "used", "sources")
                )
                and (z["order"] > 120 or key[k, i] == req),
                "baseline mismatch",
            )
            original.append(
                {"family": k, "q": i, "matched": int(z["order"] <= 120), **before}
            )
            cache = {}
            for r in plans:
                v, op = r["version"], r["op"]
                t, f, mark, evidence = eligible[k, v, op]
                if t not in cache:
                    cache[t] = observe(
                        q, old.make_parts(q, text, k, t, z["position"], "B", units)
                    )
                after, visible, _ = cache[t]
                changed = int(before["input"] != after["input"])
                target_change = int(before["target"] != after["target"])
                effective = int(bool(changed and target_change and visible))
                if v in prior.VERSIONS:
                    direct = replay.direct(text[k], t, f, op, v, visible)
                    ref = prev[k, v, op, i]
                    require(
                        str(effective) == ref["effective"] and direct == ref["direct"],
                        "011 replay",
                    )
                else:
                    require(
                        mark not in text[k] and t.count(mark) == 1, "nonunique edit"
                    )
                    direct = str(int(any(mark in w for w in visible)))
                pairs.append(
                    {
                        "family": k,
                        "version": v,
                        "op": op,
                        "body": r["body"],
                        "q": i,
                        **{"base_" + n: u for n, u in before.items()},
                        **after,
                        "changed": changed,
                        "target_changed": target_change,
                        "effective": effective,
                        "direct": direct,
                        "anchor_before": int(any(evidence in w for w in orig)),
                        "anchor_after": int(
                            any(evidence in w.replace("**", "") for w in visible)
                        ),
                        "citation_gain": "UNKNOWN",
                        "semantic_support": "UNKNOWN",
                    }
                )
        if z["order"] % 40 == 0:
            print("retrieval", z["order"], flush=True)
    emit("baseline.csv", original, write)
    emit("replay.csv", pairs, write)


def run(write=False):
    from scripts.geo012_adversarial import cases

    emit("synthetic.csv", cases(), write)
    retrieval(*execute(write), write)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    run(p.parse_args().export)
