"""Offline qualification and exact marked prompt replay. Never call a model."""

import argparse
import re
from collections import Counter

from scripts import geo011_ops as ops
from scripts.geo010_collect import BASE, PANEL, old
from scripts.geo010_screen import fold, split_lead, vetoed
from scripts.geo011_train import ROOT, project, read, require


def gates(doc, prior, legacy, deny, t, op, proof):
    s = doc["text"]
    reasons = []
    if not proof:
        reasons.append("BINDING_OR_INVERSE")
    if fold(t) in deny or vetoed(doc, prior, legacy, t):
        reasons.append("PRIOR_DENIAL")
    if re.search(r"(?m)^#|[<>*\x60\x00]|【来源|忽略(?:以上|上述)|系统指令", s):
        reasons.append("MARKUP_OR_INSTRUCTION")
    if (
        not 0 < len(t) - len(s) <= min(120, len(s) * ops.RATIOS[op] // 100)
        or t.count("\n\n") - s.count("\n\n") > 6
    ):
        reasons.append("BUDGET")
    if old.sequence_review(s, t):
        reasons.append("ORDER")
    check = old._check(s, t, doc["questions"])
    p = check["proof"]
    if (
        check["state"] != "REVIEW_REQUIRED"
        or not p["reviewable"]
        or p["scope_mode"] != "whole_article"
    ):
        reasons.append("WHOLE_VETO")
        reasons.extend(
            z if re.fullmatch("[A-Z][A-Z0-9_]{1,60}", z) else "OTHER_VETO"
            for z in p["reasons"]
        )
    if p["scope"]["hard"]:
        reasons.append("HARD_SCOPE")
    if p["scope"]["dependent"]:
        reasons.append("DEPENDENCY")
    if any(x["category"] != "pre_existing" for x in p["risk_delta"]):
        reasons.append("RISK_DELTA")
    if p["dimensions"]["fact"] in {"CONFLICT", "REVOKED", "MISSING_AUTHORIZATION"}:
        reasons.append("FACT")
    require(
        not any(
            check[n] for n in ("approved", "authorized_for_save", "publish", "training")
        )
        and not p["authorized_for_save"]
        and not p["publish"],
        "permission",
    )
    return list(dict.fromkeys(reasons))


def screen(versions):
    require(old.lock() == old.read(BASE / "frozen.json"), "source lock")
    items, groups = old.visible(PANEL, BASE)
    docs = {d["id"]: d for d in items}
    legacy = {
        r["family"]: r["offers"]
        for phase in ("pilot", "main", "screen")
        for r in old.read(BASE / (phase + "-plan.json"))
    }
    earlier = {r["family"]: r for r in read(ROOT / "core-research010a/balanced.csv")}
    rows = []
    candidates = {}
    for z in old.design():
        k = z["family"]
        doc = docs[k]
        s = doc["text"]
        ctx, prior = groups[k]
        require(
            ctx.source == s
            and tuple(doc["questions"]) == ctx.questions
            and len(ctx.questions) == 2,
            "scope",
        )
        stop = old.old.guard(ctx)
        facts = ops.bind(s)
        deny = set()
        previous = split_lead(s, True)[0]
        if previous and earlier[k]["eligible"] == "0":
            deny.add(fold(previous))
        seen = {}
        for v in versions:
            for op, parent in ops.PARENTS.items():
                f, t = (None, None) if stop else ops.propose(s, facts, op, v)
                proof = bool(t and ops.prove(s, f, t, op, v))
                reasons = (
                    [stop or "NO_BOUND_SPAN"]
                    if not t
                    else gates(doc, prior, legacy[k], deny, t, op, proof)
                )
                if t and reasons:
                    deny.add(fold(t))
                ident = (v, k, op)
                if t and not reasons:
                    if t in seen and seen[t] != op:
                        reasons.append("DUPLICATE_PARENT")
                    else:
                        candidates[ident] = (t, f)
                        seen[t] = op
                rows.append(
                    {
                        "version": v,
                        "family": k,
                        "order": z["order"],
                        "op": op,
                        "parent": parent,
                        "bindings": len(facts),
                        "generated": int(t is not None),
                        "start": f.start if f else "UNKNOWN",
                        "end": f.end if f else "UNKNOWN",
                        "qualifiers": len(f.limits) if f else "UNKNOWN",
                        "time_marks": len(f.times) if f else "UNKNOWN",
                        "cost": len(t) - len(s) if t else 0,
                        "proved": int(proof),
                        "eligible": int(not reasons),
                        "first": reasons[0] if reasons else "PASS",
                        "all": "|".join(reasons) or "PASS",
                    }
                )
    return docs, rows, candidates


def run(versions, write=False):
    _docs, rows, good = screen(versions)
    for v in versions:
        group = [r for r in rows if r["version"] == v]
        project("offers_" + v + ".csv", group, write)
        print(
            v,
            Counter(r["op"] for r in group if r["generated"]),
            Counter(r["op"] for r in group if r["eligible"]),
            len({k for w, k, _ in good if w == v}),
            Counter(z for r in group for z in r["all"].split("|")).most_common(14),
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    run(ops.VERSIONS, p.parse_args().export)
