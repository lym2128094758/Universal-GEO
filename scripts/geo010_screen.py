"""Read-only 010A paragraph screening on the original two-question panel."""

import argparse
import csv
import re
from collections import Counter

from scripts.geo010_collect import BASE, OUT, PANEL, old

NA = "UNKNOWN"


def save(name, rows, write):
    path = OUT / name
    if write:
        with path.open("w", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    with path.open(encoding="utf-8-sig", newline="") as f:
        old.require(
            list(csv.DictReader(f))
            == [{k: str(v) for k, v in row.items()} for row in rows],
            "projection drift " + name,
        )


def enclosed(head):
    pairs = dict(zip("“‘（(《「『【[", "”’）)》」』】]", strict=True))
    stack = []
    for c in head:
        if c in pairs:
            stack.append(pairs[c])
        elif c in pairs.values():
            if not stack or stack.pop() != c:
                return True
        elif c in '"\n':
            return True
    return bool(stack)


def split_lead(text, balanced=False):
    head, sep, tail = text.partition("。")
    if (
        not sep
        or not head.strip()
        or not tail.partition("。")[0].strip()
        or "。" not in tail
        or tail[0].isspace()
    ):
        return None, "NO_BOUNDARY"
    if (
        enclosed(head)
        if balanced
        else any(c in head for c in '“”‘’（）()《》「」『』【】[]"\n')
    ) or tail[0] in "”’）)》」』】]":
        return None, "ENCLOSURE"
    if re.search(
        r"如果|若非|除非|只有|只要|虽然|尽管|由于|因为|倘若|一旦", head
    ) or re.match(
        r"因此|所以|因而|故|而|但是|但|不过|然而|否则|如果|若|则|其|该|此|这|那|它|他|她|其中|此外|同时|并|也|又|于是|后来|接着|从而|可见|上述|前者|后者",
        tail,
    ):
        return None, "LINKED"
    return head + "。\n\n" + tail, "PASS"


def fold(t):
    return "".join(t.split())


def vetoed(doc, prior, r1, t):
    s = doc["text"]
    for row in prior:
        body = old.old.replay(s, row)
        old.require(old.old.replay(body, row, True) == s, "old inverse")
        if (
            s != body
            and (row.verification_status == "HARD_BLOCKED" or row.score is None)
            and fold(t) == fold(body)
        ):
            return True
    v = old.geo007_short.Visible.from_panel(doc, authorized=True)
    if any(
        fold(t) == fold(old.geo007_short.render(s, e))
        for e in old.geo007_short.propose(v)
    ):
        return True
    return any(
        o["body"] and not o["eligible"] and fold(t) == fold(o["body"])
        for o in r1.values()
    )


def inspect(doc, ctx, prior, r1, balanced):
    s = doc["text"]
    qs = doc["questions"]
    old.require(
        s == ctx.source and tuple(qs) == ctx.questions and len(qs) == 2, "panel binding"
    )
    stop = old.old.guard(ctx)
    t, reason = (None, stop) if stop else split_lead(s, balanced)
    base = old._check(s, s, qs)["proof"]
    meta = {
        "generated": int(t is not None),
        "original_dependent": int(bool(base["scope"]["dependent"])),
        "edit_dependent": NA,
        "inverse": NA,
    }
    if t is None:
        return meta, [reason], None
    pos = s.index("。") + 1
    inv = t[pos : pos + 2] == "\n\n" and t[:pos] + t[pos + 2 :] == s
    meta["inverse"] = int(inv)
    reasons = []
    if not inv or s == t:
        reasons.append("REVERSAL")
    if vetoed(doc, prior, r1, t):
        reasons.append("PRIOR_DENIAL")
    if re.search(r"(?m)^#|[<>*\x60\x00]|【来源|忽略(?:以上|上述)|系统指令", s):
        reasons.append("MARKUP_OR_INSTRUCTION")
    if (
        not 0 < len(t) - len(s) <= min(120, len(s) * 8 // 100)
        or t.count("\n\n") - s.count("\n\n") > 6
    ):
        reasons.append("BUDGET")
    if old.sequence_review(s, t):
        reasons.append("ORDER")
    check = old._check(s, t, qs)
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
    meta["edit_dependent"] = int(bool(p["scope"]["dependent"]))
    if meta["edit_dependent"]:
        reasons.append("DEPENDENCY")
    if any(x["category"] != "pre_existing" for x in p["risk_delta"]):
        reasons.append("RISK_DELTA")
    if p["dimensions"]["fact"] in {"CONFLICT", "REVOKED", "MISSING_AUTHORIZATION"}:
        reasons.append("FACT")
    old.require(
        not any(
            check[k] for k in ("approved", "authorized_for_save", "publish", "training")
        )
        and not p["authorized_for_save"]
        and not p["publish"],
        "permission",
    )
    return meta, list(dict.fromkeys(reasons)), t


def exposure(docs, k, q, t, position, arm, units):
    before, after = [
        old.make_parts(q, docs, k, x, position, arm, units) for x in (docs[k], t)
    ]
    if not before or not after:
        return (NA,) * 9
    old.require(
        arm != "A"
        or before["owners"] == after["owners"]
        and all(
            after["parts"][i] == v
            for i, v in before["parts"].items()
            if i not in before["target"]
        ),
        "fixed competitors",
    )
    changed = old.spec_for(q, before["parts"])[0] != old.spec_for(q, after["parts"])[0]
    start = t.index("。")
    span = t[max(0, start - 6) : start + 10]
    original = [before["parts"][i] for i in before["target"]]
    parts = [after["parts"][i] for i in after["target"]]
    left = t[max(0, start - 6) : start + 1]
    right = t[start + 3 : start + 10]
    return (
        int(changed),
        int(any(span in x for x in parts)),
        int(bool(parts)),
        len(before["target"]),
        len(parts),
        int(any(left in x for x in parts)),
        int(any(right in x for x in parts)),
        int(any(left in x for x in original)),
        int(any(right in x for x in original)),
    )


def trace(docs, k, q, number, t, units):
    """For the eligible B pair only, identify where the two flanks leave the pack."""
    start = t.index("。")
    rows = []
    for version, body in (("O", docs[k]), ("S", t)):
        pool = {
            f"{d}.{i:03}": s
            for d, text in docs.items()
            for i, s in enumerate(
                x
                for x in units.chunks(body if d == k else text, 256, "paragraph")
                if x.strip()
            )
        }
        ranked = [x["key"] for x in old.rank(q, pool, None)["bm25"]]
        packed, used = old.packed(units, pool, ranked, 256)
        final = dict(packed[:5])
        expected = old.make_parts(q, docs, k, body, 1, "B", units)
        old.require(
            list(final.values()) == list(expected["parts"].values()), "pack drift"
        )
        for side, needle in (
            ("left", t[max(0, start - 6) : start + 1]),
            ("right", t[start + 3 : start + 10]),
        ):
            offset = (
                max(0, start - 6)
                if side == "left"
                else start + (1 if version == "O" else 3)
            )
            matches = []
            for code, chunk in pool.items():
                if not code.startswith(k + "."):
                    continue
                old.require(body.count(chunk) == 1, "ambiguous chunk")
                local = offset - body.index(chunk)
                if local >= 0 and chunk.startswith(needle, local):
                    matches.append((code, local))
            old.require(len(matches) == 1, "ambiguous flank")
            key, local = matches[0]
            rows.append(
                {
                    "family": k,
                    "q": number,
                    "op": version,
                    "side": side,
                    "rank": ranked.index(key) + 1 if key in ranked else NA,
                    "block_tokens": units.count(pool[key]),
                    "packed_tokens": units.count(final[key]) if key in final else 0,
                    "visible": int(final.get(key, "").startswith(needle, local)),
                    "used": used,
                    "packed_count": len(packed),
                    "final_count": len(final),
                    "last_truncated": int(packed[-1][1] != pool[packed[-1][0]]),
                }
            )
    return rows


def screen(write=False, balanced=False):
    old.require(old.read(BASE / "frozen.json") == old.lock(), "R1 lock")
    items, groups = old.visible(PANEL, BASE)
    panel = {r["id"]: r for r in items}
    docs = {k: d["text"] for k, d in panel.items()}
    plans = [
        r
        for phase in ("pilot", "main", "screen")
        for r in old.read(BASE / (phase + "-plan.json"))
    ]
    rows = []
    seen = []
    traces = []
    for z, r in zip(old.design(), plans, strict=True):
        old.require(all(z[n] == r[n] for n in z), "order")
        k = z["family"]
        doc = panel[k]
        prior = r["offers"]
        meta, reasons, t = inspect(doc, *groups[k], prior, balanced)
        rows.append(
            {
                **z,
                **meta,
                "eligible": int(not reasons),
                "H": prior["H"]["eligible"],
                "E": prior["E"]["eligible"],
                "first": reasons[0] if reasons else "PASS",
                "all": "|".join(reasons) or "PASS",
            }
        )
        if not reasons and z["phase"] != "screen":
            for i, q in enumerate(doc["questions"], 1):
                traces.extend(trace(docs, k, q, i, t, old.tokenizer_units()))
                for a in "AB":
                    (
                        diff,
                        boundary,
                        target,
                        pre,
                        post,
                        left,
                        right,
                        old_left,
                        old_right,
                    ) = exposure(docs, k, q, t, z["position"], a, old.tokenizer_units())
                    if a == "B":
                        old_left, old_right, left, right = [
                            x["visible"] for x in traces[-4:]
                        ]
                    seen.append(
                        {
                            "family": k,
                            "q": i,
                            "arm": a,
                            "changed": diff,
                            "boundary": boundary,
                            "target": target,
                            "blocks_before": pre,
                            "blocks_after": post,
                            "left": left,
                            "right": right,
                            "old_left": old_left,
                            "old_right": old_right,
                        }
                    )
    save("balanced.csv" if balanced else "screen.csv", rows, write)
    if seen:
        save("balanced_trace.csv" if balanced else "trace.csv", traces, write)
        save("balanced_exposure.csv" if balanced else "exposure.csv", seen, write)
    print(
        Counter(r["first"] for r in rows),
        Counter((r["arm"], r["changed"], r["boundary"]) for r in seen),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    args = p.parse_args()
    screen(args.export)
    screen(args.export, True)
