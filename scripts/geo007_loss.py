"""Read-only loss audit of the locked 007 decision. No ranking, prompts or outcomes."""

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from geo.application import unified_competition as base
from geo.experiments import geo007_short as short
from geo.studio import bt5_safety as safety
from geo.studio.engine_v3_lab import conflicts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research/results/core-research007"
NA = "NA"
NONE = "NONE"
IDS = [f"R{i:03}" for i in range(1, 161)]
# No serialization of unknown messages, search terms or warning text.
CODES = frozenset(
    [
        "SCOPE_OR_ATTRIBUTION",
        "SUBJECT_MISMATCH",
        "OPERATION_VETO",
        "CROSS_SCOPE",
        "DEPENDENCY",
        "ARTICLE_REVIEW:COREFERENCE",
        "UNPROVEN_QUESTION",
        "UNPARSED_RELATION",
        "RETRACTED_OR_SUPERSEDED",
        "RETRACTED_OR_DISPUTED",
        "ARTICLE_REVIEW:ORDER_UNCERTAIN",
        "ATTRIBUTE_MISMATCH",
        "VALUE_DRIFT",
        "EDIT_BUDGET",
        "WHOLE_DOCUMENT_VETO",
    ]
)


def require(value, reason):
    if not value:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def rows(name):
    with (OUT / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def join(values):
    return "|".join(sorted(set(values))) or NONE


def parts(field):
    return set() if field in (NA, NONE) else set(field.split("|"))


def codes(values):
    values = set(values)
    require(values <= CODES, "unknown diagnostic")
    return join(values)


def inputs():
    pins = read(OUT / "rules.json")
    for name, h in pins.items():
        if name.startswith(("src/", "scripts/", "configs/")):
            p = ROOT / name
            require(p.resolve().is_relative_to(ROOT), "rule path")
            require(
                list(hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).digest())
                == h,
                "rule drift",
            )
    offers = rows("offers.csv")
    families = rows("families.csv")
    require(
        len(offers) == 960 and [x["family"] for x in families] == IDS, "locked census"
    )
    require(
        not any(int(x["eligible"]) or x["gain"] != "UNKNOWN" for x in offers),
        "unexpected downstream stage",
    )
    require(
        all(x["sampled"] == x["opportunity"] == "0" for x in families),
        "not the empty lock",
    )
    grouped = defaultdict(list)
    for r in offers:
        group = grouped[r["family"]]
        require(int(r["ordinal"]) == len(group), "offer order")
        group.append(r)
    require(list(grouped) == IDS, "locked family keys")
    return families, grouped


def funnel(item, stop, edits):
    """Reconstruct both generation paths, including the two non-head index routes."""
    source = item["text"]
    qs = item["questions"]
    inputs = [0] * 8
    if stop == "INPUT":
        require(
            any(x in source for x in "<>\0")
            and len(source) <= 12000
            and len(set(qs)) == 2
            and all(q.strip() and len(q) <= 300 and "\0" not in q for q in qs),
            "unexplained input stop",
        )
        status = "INPUT_CHAR"
    elif stop == "PLAN_STOP":
        require(not conflicts(source), "different plan stop")
        status = "NO_UNIQUE_PLAN_SLOT"
    else:
        require(not stop, "unclassified stop")
        spans = short.sentence_spans(source)
        status = "OPEN" if len(spans) >= 2 and "。" in source else "NO_USABLE_SENTENCES"
        if status == "OPEN":
            first = source[: spans[0][1]]
            for i, (lo, hi) in enumerate(spans):
                text = source[lo:hi]
                m = short.STATEMENT.fullmatch(text)
                if lo and m:
                    inputs[0] += 1
                    if short._name(m["name"]):
                        inputs[1] += 1
                        if any(short._align(m["name"], q) for q in qs):
                            inputs[2] += 1
                            if any(
                                len(short._grams(q) & short._grams(text)) >= 2
                                for q in qs
                            ):
                                inputs[3] += 1
                                inputs[4] += int(m["name"] not in first)
                if i:
                    terms = [m[0] for m in short.TITLE.finditer(source, lo, hi)]
                    terms.extend(
                        m[1]
                        for m in short.DELIMITED.finditer(source, lo, hi)
                        if short.NOMINAL.fullmatch(m[1]) and short._name(m[1])
                    )
                    for term in terms:
                        inputs[5] += 1
                        if any(short._align(term, q) for q in qs):
                            inputs[6] += 1
                            inputs[7] += int(term not in first)
    names = (
        "shape",
        "safe",
        "aligned",
        "overlap",
        "head_gap",
        "other",
        "other_aligned",
        "other_gap",
    )
    counts = dict(zip(names, inputs, strict=True))
    counts["lead"] = sum(e.parent == short.LEAD for e in edits)
    counts["index"] = sum(e.parent == short.INDEX for e in edits)
    return {
        "family": item["id"],
        "scope_detail": status,
        **counts,
        **stages(status, counts),
    }


def stages(status, c):
    a, b, d, e, g, p, q, r, l, t = (
        int(c[k])
        for k in (
            "shape",
            "safe",
            "aligned",
            "overlap",
            "head_gap",
            "other",
            "other_aligned",
            "other_gap",
            "lead",
            "index",
        )
    )
    require(
        a >= b >= d >= e >= g >= 0
        and p >= q >= r >= 0
        and l == e * 2
        and max(g, r) <= t <= g + r,
        "generation mismatch",
    )
    if status != "OPEN":
        require(a == p == 0, "closed scope generation")
        return {"lead_loss": status, "index_loss": status}
    return {
        "lead_loss": "GENERATED"
        if l
        else "NO_PATTERN"
        if not a
        else "NO_SAFE_HEAD"
        if not b
        else "NO_QUERY_ALIGNMENT"
        if not d
        else "LOW_OVERLAP",
        "index_loss": "GENERATED"
        if t
        else "NO_NAME_SOURCE"
        if not b + p
        else "NO_QUERY_ALIGNMENT"
        if not d + q
        else "LOW_OVERLAP"
        if not e + q
        else "IN_FIRST_SENTENCE",
    }


def whole(v, body):
    check = short._check(v.source, body, list(v.questions))
    proof = check["proof"]
    scope = proof["scope"]
    require(
        proof["scope_mode"] == "whole_article"
        and not any(
            check[k] for k in ("authorized_for_save", "training", "publish", "approved")
        )
        and not proof["authorized_for_save"]
        and not proof["publish"],
        "non-review path",
    )
    require(
        check["state"] in {"REVIEW_REQUIRED", "HARD_BLOCK"}
        and proof["dimensions"]["fact"] in {"CONFLICT", "INSUFFICIENT_EVIDENCE"},
        "unexpected review state",
    )
    flags = join(
        k
        for k, on in [
            ("BLOCK", check["state"] == "HARD_BLOCK"),
            ("NOT_REVIEWABLE", not proof["reviewable"]),
            ("HARD_SCOPE", scope["hard"]),
            ("DEPENDENT", scope["dependent"]),
            ("FACT_CONFLICT", proof["dimensions"]["fact"] == "CONFLICT"),
        ]
        if on
    )
    dep = join(
        k
        for k, on in [
            ("HEAD", any(safety._HEAD.search(t) for t in scope["dependent"])),
            (
                "MISSING_SUBJECT",
                any(not safety._subject(t) for t in scope["dependent"]),
            ),
            (
                "NO_EDIT_SUBJECT",
                bool(scope["dependent"]) and not scope["changed_subjects"],
            ),
        ]
        if on
    )
    require((dep != NONE) == bool(scope["dependent"]), "unexplained dependency")
    return flags, codes(proof["reasons"]), dep


def legacy_span(s, t):
    spans = [
        (lo, hi)
        for lo, hi in short.sentence_spans(s)
        if lo and any(s[lo:hi] + sep + s[:lo] + s[hi:] == t for sep in ("", "\n\n"))
    ]
    require(len(spans) == 1, "ambiguous old lead")
    return spans[0]


def scope_probe(v, lo, hi):
    s = v.source
    text = s[lo:hi]
    m = short.STATEMENT.fullmatch(text)

    def closed(chunk):
        units = short.sentence_spans(chunk)
        return "".join(chunk[a:b] for a, b in units) == chunk and all(
            short._closed(chunk[a:b]) for a, b in units
        )

    matched = bool(
        m
        and any(
            short._relation_in_question(m, q)
            and (binding := short._bind(s, q))
            and binding.text == text
            for q in v.questions
        )
    )
    return join(
        k
        for k, on in [
            ("SENTENCE", not short._closed(text)),
            ("PREFIX", not closed(s[:lo])),
            ("SUFFIX", not closed(s[hi:])),
            (
                "RELATION",
                not m
                or not any(short._relation_in_question(m, q) for q in v.questions),
            ),
            ("QUESTION_BINDING", not matched),
        ]
        if on
    )


def move_check(s, lo, hi):
    canonical = s[lo:hi] + "\n\n" + s[:lo] + s[hi:]
    op = short.verify_edit(s, canonical, mode="move", spans=[(lo, hi)])
    return (
        canonical,
        join(
            k
            for k, on in [
                ("HARD_BLOCK", op["state"] == "HARD_BLOCK"),
                ("INVERSE", not op["restored"]),
                ("NO_PROOF", not op["operation_proved"]),
                ("ARTICLE", op.get("gate") == "BLOCK"),
                ("WP13", op.get("wp13") == "BLOCKED"),
            ]
            if on
        ),
        codes(op["reasons"]),
    )


def budget(characters, charge, paragraphs, parent):
    fraction = base.registry().cards[parent]["definition"]["hard_constraints"][
        "max_edit_ratio"
    ]
    ratio_cap = int(fraction * characters)
    limit = min(120, ratio_cap)
    return {
        "ratio_bp": round(fraction * 10000),
        "ratio_cap": ratio_cap,
        "limit": limit,
        "used_bp": charge * 10000 // characters,
        "over_chars": max(0, charge - limit),
        "budget_flags": join(
            k
            for k, on in [
                ("RATIO", charge > ratio_cap),
                ("ABSOLUTE", charge > 120),
                ("PARAGRAPHS", paragraphs > 6),
            ]
            if on
        ),
    }


def audit_offer(v, row, body, edit, denied):
    s = v.source
    parent = row["parent"]
    bound = edit is not None
    lo = hi = None
    std = std_notes = move = move_notes = claim = NA
    state = "BOUND"
    prior = denied.get("".join(body.split()), [])
    if parent == short.LEAD:
        lo, hi = (edit.start, edit.end) if bound else legacy_span(s, body)
        canonical, move, move_notes = move_check(s, lo, hi)
        std, std_notes, _ = whole(v, canonical)
        claim = scope_probe(v, lo, hi)
        if not bound:
            m = short.STATEMENT.fullmatch(s[lo:hi])
            state = (
                "NO_PATTERN"
                if not m
                else "NO_SAFE_HEAD"
                if not short._name(m["name"])
                else "NO_QUERY_ALIGNMENT"
                if not any(short._align(m["name"], q) for q in v.questions)
                else "OTHER_LAYOUT_OR_OVERLAP"
            )
    elif parent == short.SUMMARY:
        require(not bound and len(s) <= 2500, "summary contract")
        state = "BELOW_LONG_MINIMUM"
    else:
        require(bound and parent == short.INDEX, "unexpected adapter")
    whole_flags, notes, dep = whole(v, body)
    delta = sum(
        b - a + d - c
        for k, a, b, c, d in SequenceMatcher(
            None, s, body, autojunk=False
        ).get_opcodes()
        if k != "equal"
    )
    charge = max(delta, 2 * (hi - lo) + len(body) - len(s)) if lo is not None else delta
    (patch,) = base.patch(s, body)
    paragraphs = 1 + max(patch.before.count("\n"), patch.after.count("\n"))
    cost = budget(len(s), charge, paragraphs, parent)
    if bound:
        w = short.certify(v, edit, body)
        flags = short.checks(v, w, body)
        if prior:
            flags.append("PRIOR_HARD_VETO")
        require(
            w.cost == charge
            and w.paragraphs == paragraphs
            and w.budget == cost["limit"],
            "proof disagreement",
        )
    else:
        flags = [
            "LONG_SUMMARY_MIN_LENGTH"
            if parent == short.SUMMARY
            else "NO_NEW_SCOPE_PROOF"
        ]
    require(
        "|".join(flags) == row["reason"] and charge == int(row["cost"]),
        "locked denial drift",
    )
    return {
        k: row[k] for k in ("family", "ordinal", "route", "method", "parent", "body")
    } | {
        "source_chars": len(s),
        "diff_chars": delta,
        "charge": charge,
        "paragraph_count": paragraphs,
        **cost,
        "binding": state,
        "claim_flags": claim,
        "prior_ordinals": join(str(i) for i, _ in prior),
        "prior_reasons": codes(z for _, x in prior for z in x.preconditions),
        "move": move,
        "move_notes": move_notes,
        "standard": std,
        "standard_notes": std_notes,
        "whole": whole_flags,
        "whole_notes": notes,
        "dependency": dep,
        "gates": join(flags),
        "gate_count": len(flags),
    }


def replay(panel, receipts):
    families, groups = inputs()
    from scripts.geo007_selection_check import check as validate_selection

    validate_selection()
    lock = receipts.resolve().parent.parent / "geo007" / "selection.json"
    require(
        not lock.is_symlink()
        and lock.is_file()
        and list(hashlib.sha256(lock.read_bytes().replace(b"\r\n", b"\n")).digest())
        == read(OUT / "selection_pin.json")["sealed_bytes"],
        "private seal mismatch",
    )
    expected = read(lock)
    for f, key in ((panel, "panel"), (receipts, "receipts")):
        require(
            f.is_file()
            and not f.is_symlink()
            and not f.resolve().is_relative_to(ROOT)
            and list(hashlib.sha256(f.read_bytes()).digest()) == expected[key],
            "unauthorized input version",
        )
    source = read(panel)
    previous = read(receipts)
    require(
        [x["id"] for x in source] == [x["family"] for x in previous] == IDS,
        "input scope",
    )
    funnels = []
    details = []
    for item, packet, family in zip(source, previous, families, strict=True):
        require(
            set(item) == {"id", "text", "questions"}
            and type(item["questions"]) is list
            and len(item["questions"]) == 2,
            "visible only",
        )
        k = item["id"]
        s = item["text"]
        qs = tuple(item["questions"])
        table = groups[k]
        old = [r for r in table if r["route"] != "RESEARCH"]
        new = [r for r in table if r["route"] == "RESEARCH"]
        records = sorted(packet["records"], key=lambda x: x["candidate_id"])
        require(
            len(old) == len(records) == len({x["candidate_id"] for x in records}),
            "receipt census",
        )
        aliases = {s: "B0"}
        denied = defaultdict(list)
        recheck = []
        for i, (r, record) in enumerate(zip(old, records, strict=True)):
            x = base.Candidate.model_validate_json(json.dumps(record))
            require(
                x.article_version_id == base.digest(s)
                and x.query_cluster_id == short.fingerprint(qs)
                and x.method == r["method"]
                and x.strategy_id == r["parent"],
                "receipt version",
            )
            t = base.replay(s, x)
            require(base.replay(t, x, True) == s, "inverse drift")
            alias = (
                aliases.setdefault(t, "B" + str(len(aliases)))
                if x.generation_status == "SUCCESS"
                else "UNKNOWN"
            )
            require(alias == r["body"], "old body class")
            if x.verification_status == "HARD_BLOCKED" and t != s:
                denied["".join(t.split())].append((i, x))
            if r["old_eligible"] == "1":
                require(
                    x.verification_status == "PENDING_REVIEW", "unexpected old state"
                )
                recheck.append((r, t))
        stop = base.guard(base.Context(s, qs))
        require((stop or "OPEN") == family["scope"], "scope drift")
        v = None if stop else short.Visible.from_panel(item, authorized=True)
        edits = short.propose(v) if v else ()
        funnels.append(funnel(item, stop, edits))
        hits = {short.render(s, e): e for e in edits}
        for r, t in recheck:
            details.append(audit_offer(v, r, t, hits.get(t), denied))
        for r, e in zip(new, edits, strict=True):
            t = short.render(s, e)
            require(
                e.kind == r["method"]
                and e.parent == r["parent"]
                and aliases.setdefault(t, "B" + str(len(aliases))) == r["body"],
                "new identity",
            )
            details.append(audit_offer(v, r, t, e, denied))
    return funnels, details


def public(funnels, details):
    families, groups = inputs()
    require([x["family"] for x in funnels] == IDS, "funnel coverage")
    target = [
        r
        for group in groups.values()
        for r in group
        if r["route"] == "RESEARCH" or r["old_eligible"] == "1"
    ]
    require(len(details) == len(target) == 57, "loss coverage")
    by = defaultdict(list)
    for x, row in zip(details, target, strict=True):
        require(
            all(
                x[k] == row[k]
                for k in ("family", "ordinal", "route", "method", "parent", "body")
            ),
            "detached row",
        )
        flags = parts(x["gates"])
        require(
            flags == parts(row["reason"]) and len(flags) == int(x["gate_count"]) > 0,
            "denial set",
        )
        charge, n, p = map(int, (x["charge"], x["source_chars"], x["paragraph_count"]))
        require(
            charge == int(row["cost"]) >= int(x["diff_chars"]) > 0 and p > 0 and n > 0,
            "cost drift",
        )
        require(
            all(
                str(x[k]) == str(value)
                for k, value in budget(n, charge, p, x["parent"]).items()
            ),
            "cost limits",
        )
        require((x["binding"] == "BOUND") == bool(int(row["bound"])), "binding")
        if row["bound"] == "1":
            require(
                p == int(row["paragraphs"]) and int(x["limit"]) == int(row["budget"]),
                "budget projection",
            )
            for name, key in [
                ("WHOLE_VETO", "whole"),
                ("STANDARD_MOVE_VETO", "standard"),
                ("MOVEMENT_PROOF", "move"),
                ("EDIT_BUDGET", "budget_flags"),
                ("PRIOR_HARD_VETO", "prior_ordinals"),
            ]:
                require((name in flags) == bool(parts(x[key])), "gate projection")
        require(
            ("DEPENDENT" in parts(x["whole"])) == bool(parts(x["dependency"])),
            "dependency disagreement",
        )
        for key in ("prior_reasons", "whole_notes", "standard_notes", "move_notes"):
            codes(parts(x[key]))
        prior = parts(x["prior_ordinals"])
        require(bool(prior) == bool(parts(x["prior_reasons"])), "missing prior proof")
        for i in prior:
            require(i.isdecimal() and int(i) < int(x["ordinal"]), "invalid prior slot")
            old = groups[x["family"]][int(i)]
            require(
                old["route"] == "RECHECK"
                and old["method"] == "conclusion_lead"
                and old["old_eligible"] == "0"
                and old["reason"] == "PRIOR_BLOCK",
                "prior linkage",
            )
        if row["route"] == "RESEARCH":
            by[x["family"]].append(x)
    cross = []
    for f, h in zip(funnels, families, strict=True):
        group = by[f["family"]]
        require(
            f["scope_detail"]
            in {"OPEN", "INPUT_CHAR", "NO_UNIQUE_PLAN_SLOT", "NO_USABLE_SENTENCES"}
            and {"INPUT_CHAR": "INPUT", "NO_UNIQUE_PLAN_SLOT": "PLAN_STOP"}.get(
                f["scope_detail"], "OPEN"
            )
            == h["scope"],
            "stop projection",
        )
        require(
            all(f[k] == value for k, value in stages(f["scope_detail"], f).items()),
            "funnel projection",
        )
        lead = [x for x in group if x["parent"] == short.LEAD]
        index = [x for x in group if x["parent"] == short.INDEX]
        require(
            len(lead) == int(f["lead"])
            and len(index) == int(f["index"])
            and len(group) == int(h["new_edits"]),
            "family linkage",
        )
        for a in lead:
            for b in index:
                left, right = parts(a["gates"]), parts(b["gates"])
                cross.append(
                    {
                        "family": f["family"],
                        "lead": a["ordinal"],
                        "index": b["ordinal"],
                        "different": int(a["body"] != b["body"]),
                        "common": join(left & right),
                        "lead_only": join(left - right),
                        "index_only": join(right - left),
                        "lead_whole": a["whole"],
                        "index_whole": b["whole"],
                    }
                )

    def describe(items):
        def overlapping(key):
            return dict(
                sorted(Counter(z for x in items for z in parts(x[key])).items())
            )

        return {
            "offers": len(items),
            "families": len({x["family"] for x in items}),
            "bodies": len({(x["family"], x["body"]) for x in items}),
            "gates_per_offer": Counter(str(x["gate_count"]) for x in items),
            "single": Counter(x["gates"] for x in items if int(x["gate_count"]) == 1),
            "binding": Counter(x["binding"] for x in items),
            "whole_alone": Counter(
                x["whole"] for x in items if x["gates"] == "WHOLE_VETO"
            ),
            "whole_combinations": Counter(x["whole"] for x in items),
            "prior_unique_rows": len(
                {(x["family"], i) for x in items for i in parts(x["prior_ordinals"])}
            ),
            "prior_combinations": Counter(x["prior_reasons"] for x in items),
            "body_min_gates": Counter(
                str(
                    min(
                        int(x["gate_count"])
                        for x in items
                        if (x["family"], x["body"]) == key
                    )
                )
                for key in {(x["family"], x["body"]) for x in items}
            ),
            "budget_combinations": Counter(x["budget_flags"] for x in items),
            "binding_diagnostics_only": sum(x["binding"] != "BOUND" for x in items),
            "overlap": {
                k: overlapping(k)
                for k in (
                    "gates",
                    "budget_flags",
                    "claim_flags",
                    "prior_reasons",
                    "move",
                    "move_notes",
                    "standard",
                    "whole",
                    "whole_notes",
                    "dependency",
                )
            },
        }

    new = [x for x in details if x["route"] == "RESEARCH"]
    old = [x for x in details if x["route"] == "RECHECK"]
    return cross, {
        "families": len(funnels),
        "no_generation": sum(not by[f["family"]] for f in funnels),
        "lead": Counter(f["lead_loss"] for f in funnels),
        "both_missing": Counter(
            f["lead_loss"] + "|" + f["index_loss"]
            for f in funnels
            if not by[f["family"]]
        ),
        "index": Counter(f["index_loss"] for f in funnels),
        "cross_families": len({x["family"] for x in cross}),
        "cross_pairs": len(cross),
        "cross_distinct_bodies": len(
            {
                (x["family"], a["body"], b["body"])
                for x in cross
                for a in by[x["family"]]
                for b in by[x["family"]]
                if a["ordinal"] == x["lead"] and b["ordinal"] == x["index"]
            }
        ),
        "new": describe(new),
        "old": describe(old),
        "new_lead": describe([x for x in new if x["parent"] == short.LEAD]),
        "new_index": describe([x for x in new if x["parent"] == short.INDEX]),
    }


def save(name, items):
    import io

    if isinstance(items, list):
        stream = io.StringIO()
        w = csv.DictWriter(stream, fieldnames=list(items[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(items)
        text = stream.getvalue()
    else:
        text = json.dumps(items, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    path = OUT / name
    if path.exists():
        require(path.read_text(encoding="utf8") == text, "existing output differs")
    else:
        with path.open("x", encoding="utf8", newline="") as f:
            f.write(text)


def check():
    cross, stats = public(rows("loss_funnel.csv"), rows("loss_offers.csv"))
    require(
        [{k: str(v) for k, v in x.items()} for x in cross] == rows("loss_cross.csv")
        and stats == read(OUT / "loss_summary.json"),
        "bad public projection",
    )
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--rebuild", nargs=2, type=Path, metavar=("VISIBLE_INPUT", "RECEIPTS")
    )
    args = p.parse_args()
    if args.rebuild:
        panel, receipts = args.rebuild
        require(
            panel.name == "input.json" and receipts.name == "private-receipts.json",
            "scope",
        )
        f, d = replay(panel, receipts)
        c, s = public(f, d)
        for name, data in (
            ("loss_funnel.csv", f),
            ("loss_offers.csv", d),
            ("loss_cross.csv", c),
            ("loss_summary.json", s),
        ):
            save(name, data)
    result = check()
    print(
        result["families"],
        result["new"]["offers"],
        result["old"]["offers"],
        result["cross_pairs"],
    )
