"""Independent, read-only GEO007 selection recount. Standard library and public files only."""

import csv
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AREA = "research/results/core-research007/"
PANEL = tuple(f"R{i:03d}" for i in range(1, 161))
U = "UNKNOWN"
L, I, S = "STR_CORE_0001", "STR_CORE_0009", "STR_CORE_0002"
ADAPTER = {"INLINE_LEAD": L, "BLOCK_LEAD": L, "TERM_INDEX": I}
CONTROLS = {"GEO", "FIXED_SHORT", "NO_OP", "ORIGINAL"}
OFFERS = [
    "family",
    "ordinal",
    "route",
    "method",
    "parent",
    "body",
    "generated",
    "old_eligible",
    "bound",
    "replayed",
    "cost",
    "budget",
    "paragraphs",
    "reason",
    "eligible",
    "gain",
    "changed_inputs",
    "coverage",
    "registered_executor",
]
DETAIL = [
    "family",
    "ordinal",
    "question",
    "bound",
    "pre",
    "post",
    "anchor_pre",
    "anchor_post",
    "changed",
    "core",
    "gain",
    "index_bm25_drop",
    "pre_tokens",
    "post_tokens",
]
FAMILIES = [
    "family",
    "original",
    "prior_slots",
    "prior_qualified",
    "generated",
    "generated_parents",
    "new_edits",
    "distinct_edits",
    "qualified",
    "parents",
    "distinct_qualified",
    "visible_gain",
    "visible_changed",
    "lead",
    "index",
    "opportunity",
    "sampled",
    "status",
    "scope",
    "lead_stage",
    "index_stage",
]
GENERAL = {
    "FORMAT_OR_PROTECTED",
    "DISPUTE_OR_AMBIGUITY",
    "REPEATED_ENTITY",
    "OPEN_SCOPE",
    "EDIT_BUDGET",
    "ORDER",
    "ALREADY_EARLY",
    "WHOLE_VETO",
    "PRIOR_HARD_VETO",
}
SPECIAL = {
    L: {
        "NO_INDEPENDENT_CLAIM",
        "DEPENDENT_SCOPE",
        "QUOTED_OR_NESTED",
        "MOVEMENT_PROOF",
        "STANDARD_MOVE_VETO",
    },
    I: {"NAME_BOUNDARY", "INDEX_SCOPE"},
}
# Independent commitments to the signed-off public starting point and path census.
# fmt: off
BASE = {
    "research/results/core-research007/protocol_pins.json": (120, 23, 193, 220, 125, 8, 75, 61, 41, 41, 174, 136, 57, 56, 70, 197, 153, 142, 247, 147, 48, 18, 91, 10, 139, 166, 112, 130, 201, 188, 239, 245),
    "research/results/geo001-round2/identities.csv": (129, 152, 5, 5, 201, 255, 64, 203, 111, 195, 50, 201, 34, 181, 183, 189, 70, 141, 121, 200, 180, 41, 75, 197, 124, 166, 114, 207, 77, 73, 148, 210),
    "research/results/geo001-round2/guard.csv": (53, 252, 116, 181, 26, 225, 18, 205, 148, 159, 66, 184, 80, 19, 105, 10, 101, 204, 44, 97, 202, 100, 214, 24, 194, 16, 105, 108, 162, 200, 45, 5),
    "research/results/geo001-round1/pool.csv": (183, 125, 63, 148, 131, 207, 179, 170, 194, 59, 152, 219, 158, 9, 209, 198, 80, 180, 129, 69, 31, 160, 152, 246, 139, 231, 154, 47, 224, 192, 69, 131),
    "research/results/core-research007/rules.json": (88, 100, 121, 56, 58, 154, 252, 63, 89, 51, 136, 130, 88, 37, 57, 19, 102, 200, 21, 205, 93, 118, 61, 84, 13, 219, 173, 118, 128, 11, 157, 104),
}
PATHS = (108, 104, 110, 150, 58, 72, 61, 139, 5, 10, 13, 98, 200, 212, 138, 217, 169, 191, 136, 74, 75, 72, 166, 180, 101, 213, 13, 176, 0, 37, 219, 156)
PUBLIC_SNAPSHOT = (153, 75, 246, 195, 173, 156, 135, 116, 192, 56, 217, 105, 113, 201, 175, 235, 132, 2, 196, 220, 165, 117, 94, 245, 238, 161, 93, 101, 121, 230, 231, 46)
# fmt: on


def demand(ok, reason):
    if not ok:
        raise ValueError(reason)


def number(x, cap=None):
    demand(
        isinstance(x, str) and re.fullmatch(r"0|[1-9][0-9]*", x), "noncanonical integer"
    )
    n = int(x)
    demand(cap is None or n <= cap, "count out of range")
    return n


def bit(x):
    return number(x, 1)


def unique(pairs):
    demand(len(dict(pairs)) == len(pairs), "duplicate key")
    return dict(pairs)


def public(name):
    path = ROOT / name
    demand(
        path.resolve() == path and path.is_relative_to(ROOT) and path.is_file(),
        "missing or indirect public file",
    )
    return path


def obj(name):
    return json.loads(
        public(name).read_text(encoding="utf-8-sig"), object_pairs_hook=unique
    )


def hashfile(name):
    return hashlib.sha256(public(name).read_bytes().replace(b"\r\n", b"\n")).digest()


def checksum(value):
    demand(
        type(value) is list
        and len(value) == 32
        and all(type(x) is int and 0 <= x < 256 for x in value),
        "digest encoding",
    )
    return bytes(value)


def attest():
    for name, pin in BASE.items():
        demand(hashfile(name) == bytes(pin), "baseline changed")
    plan = obj(AREA + "protocol_pins.json")
    demand(
        set(plan)
        == {AREA + "protocol.json", "research/review/core-research007/protocol.md"},
        "protocol path",
    )
    rules = obj(AREA + "rules.json")
    demand(
        len(rules) == 44
        and hashlib.sha256("\n".join(sorted(rules)).encode()).digest() == bytes(PATHS),
        "rule inventory",
    )
    for manifest in (plan, rules):
        for name, d in manifest.items():
            demand(checksum(d) == hashfile(name), "file digest mismatch: " + name)
    pin = obj(AREA + "selection_pin.json")
    demand(
        set(pin) == {"sealed_bytes"} and any(checksum(pin["sealed_bytes"])),
        "private pin syntax",
    )


def rows(name, fields=None):
    with public(name).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        header = reader.fieldnames
        demand(
            header
            and len(set(header)) == len(header)
            and (not fields or header == fields),
            "column drift",
        )
        data = list(reader)
        demand(
            all(None not in x and None not in x.values() for x in data), "ragged rows"
        )
        return data


def index(data):
    result = {}
    for x in data:
        k = (x["family"], number(x["ordinal"]))
        demand(k[0] in PANEL and k not in result, "unknown family or duplicate slot")
        result[k] = x
    return result


def prior():
    pool = index(rows("research/results/geo001-round1/pool.csv"))
    guard = index(rows("research/results/geo001-round2/guard.csv"))
    identities = index(rows("research/results/geo001-round2/identities.csv"))
    demand(
        len(pool) == 915 and pool.keys() == guard.keys() == identities.keys(),
        "legacy universe",
    )
    demand(
        Counter((bit(x["before"]), bit(x["after"])) for x in guard.values())
        == {(0, 0): 888, (1, 0): 15, (1, 1): 12},
        "guard transition",
    )
    scope = {}
    for k, h in pool.items():
        g, m = guard[k], identities[k]
        control = h["method"] in CONTROLS
        demand(
            m["eligible"] == g["after"]
            and (h["method"], h["strategy"]) == (m["method"], m["strategy"])
            and bit(g["after"]) == int(not control and h["gate"] == "PENDING_REVIEW")
            and (g["reason"] == "CONTROL_ONLY") == control,
            "prior eligibility or identity",
        )
        if h["method"] == "ORIGINAL":
            scope[k[0]] = "OPEN" if h["reason"] == "CONTROL_ONLY" else h["reason"]
    demand(set(scope) == set(PANEL), "missing original")
    return pool, guard, identities, scope


def visible(questions, parent):
    demand(
        [d["question"] for d in questions] == ["1", "2"],
        "not exactly two visible questions",
    )
    gained = changed = covered = 0
    lost = drop = core = False
    for d in questions:
        active = bit(d["core"])
        core |= bool(active)
        if active:
            drop |= bool(bit(d["index_bm25_drop"]))
        else:
            demand(d["index_bm25_drop"] == U, "unmeasured retrieval")
        before, after = (number(d[f + "_tokens"], 256) for f in ("pre", "post"))
        diff = bit(d["changed"])
        changed += diff
        demand(
            before and after and (diff or before == after),
            "length or prompt inconsistency",
        )
        indicators = [d[f] for f in ("pre", "post", "anchor_pre", "anchor_post")]
        if bit(d["bound"]):
            a, b, x, y = map(bit, indicators)
            demand(
                a <= x and b <= y and d["gain"] == str(b - a),
                "bundle or anchor mismatch",
            )
            lost |= a > b or x > y
            gained += b > a
            covered += y
        else:
            demand(set(indicators + [d["gain"]]) == {U}, "invented measurement")
    demand(core, "no aligned visible question")
    veto = []
    if lost:
        veto.append("VISIBLE_EVIDENCE_LOSS")
    if parent == I and drop:
        veto.append("INDEX_RETRIEVAL_LOSS")
    return (gained, changed, covered), "|".join(veto) or "PENDING_REVIEW"


def verify_offer(r, history, details, denied):
    kind, parent, reason = r["method"], r["parent"], r["reason"]
    body = r["body"]
    charge = number(r["cost"])
    linked = bit(r["bound"])
    ready = bit(r["eligible"])
    demand(
        bit(r["registered_executor"]) == 0
        and bit(r["replayed"]) == int(body != U)
        and bit(r["generated"]) == int(body not in {"B0", U})
        and ready == int(reason == "PENDING_REVIEW"),
        "inconsistent flags",
    )
    if history:
        h, g, m = history
        control = kind in CONTROLS
        demand(
            (kind, parent, r["old_eligible"])
            == (h["method"], h["strategy"], g["after"])
            and r["route"] == ("CONTROL" if control else "RECHECK")
            and r["generated"] == m["actual_change"]
            and (body != U) == (h["generated"] == "SUCCESS")
            and linked <= bit(g["after"]),
            "old slot relabelled",
        )
        if not linked:
            wanted = (
                ("IDENTITY" if kind == "ORIGINAL" else "CONTROL_ONLY")
                if control
                else (
                    "PRIOR_BLOCK"
                    if g["after"] == "0"
                    else "LONG_SUMMARY_MIN_LENGTH"
                    if parent == S
                    else "NO_NEW_SCOPE_PROOF"
                )
            )
            demand(
                reason == wanted and charge == number(h["cost"]), "legacy disposition"
            )
        else:
            demand(parent == L, "ineligible summary or control")
    else:
        demand(
            r["route"] == "RESEARCH"
            and ADAPTER.get(kind) == parent
            and r["old_eligible"] == "0"
            and linked
            and r["generated"] == "1",
            "adapter identity",
        )
    metrics = [r[n] for n in ("gain", "changed_inputs", "coverage")]
    if linked:
        cap, paras = number(r["budget"], 120), number(r["paragraphs"])
        demand(paras > 0 and parent in SPECIAL, "bound offer fields")
        over = not (0 < charge <= cap and paras <= 6)
        if details:
            values, outcome = visible(details, parent)
            demand(
                not over
                and body not in denied
                and reason == outcome
                and tuple(map(number, metrics)) == values,
                "visible disposition",
            )
        else:
            tags = reason.split("|")
            demand(
                len(tags) == len(set(tags))
                and set(tags) <= GENERAL | SPECIAL[parent]
                and over == ("EDIT_BUDGET" in tags)
                and (body not in denied or "PRIOR_HARD_VETO" in tags),
                "invalid gate reason",
            )
    else:
        demand(
            r["budget"] == r["paragraphs"] == U and not details and not ready,
            "unbound exposure",
        )
    if not details:
        demand(set(metrics) == {U} and not ready, "scores without observations")


def inspect_offers(offers, questions, baseline):
    pool, guard, identities, scope = baseline
    offers_by_key = index(offers)
    demand(pool.keys() <= offers_by_key.keys(), "prior slot dropped")
    observed = defaultdict(list)
    for d in questions:
        k = (d["family"], number(d["ordinal"]))
        demand(k in offers_by_key, "detached observation")
        observed[k].append(d)
    by = defaultdict(list)
    for k in offers_by_key:
        by[k[0]].append(k)
    demand(set(by) == set(scope), "family coverage")
    for fam, keys in by.items():
        demand(
            [i for _, i in keys] == list(range(len(keys))), "ordinal gap or reordering"
        )
        identity = {
            identities[k]["body_id"]: "B0"
            for k in keys
            if k in pool and pool[k]["method"] == "ORIGINAL"
        }
        seen = {"B0"}
        denied = {
            offers_by_key[k]["body"]
            for k in keys
            if k in pool and pool[k]["gate"] == "HARD_BLOCKED"
        }
        pre = {}
        budgets = {}
        verified_bodies = {}
        for k in keys:
            row = offers_by_key[k]
            body = row["body"]
            if body != U and body not in seen:
                demand(body == "B" + str(len(seen)), "noncanonical body alias")
                seen.add(body)
            history = None
            if k in pool:
                history = (pool[k], guard[k], identities[k])
                old = identities[k]["body_id"]
                demand(
                    (old == U) == (body == U)
                    and identity.setdefault(old, body) == body
                    and len(set(identity.values())) == len(identity),
                    "prior body collision",
                )
            demand(
                scope[fam] == "OPEN" or (history and row["eligible"] == "0"),
                "closed family",
            )
            verify_offer(row, history, observed[k], denied)
            if row["bound"] == "1":
                demand(
                    budgets.setdefault(row["parent"], row["budget"]) == row["budget"],
                    "inconsistent parent budget",
                )
                signature = tuple(
                    row[name]
                    for name in (
                        "cost",
                        "paragraphs",
                        "eligible",
                        "reason",
                        "gain",
                        "changed_inputs",
                        "coverage",
                    )
                )
                demand(
                    verified_bodies.setdefault((row["parent"], body), signature)
                    == signature,
                    "inconsistent duplicate assessment",
                )
            for q in observed[k]:
                base = tuple(q[n] for n in ("bound", "pre", "anchor_pre", "pre_tokens"))
                demand(
                    pre.setdefault(q["question"], base) == base,
                    "inconsistent baseline retrieval",
                )
    return {fam: [offers_by_key[k] for k in keys] for fam, keys in by.items()}


def pair(accepted):
    # Select the best entry, remove all aliases of its parent OR body, then repeat.
    def quality(r):
        gains = tuple(number(r[x], 2) for x in ("gain", "changed_inputs", "coverage"))
        return (
            *gains,
            -number(r["cost"], 120),
            -int(r["parent"][-4:]),
            -number(r["ordinal"]),
        )

    if not accepted:
        return []
    first = max(accepted, key=quality)
    rest = [
        r
        for r in accepted
        if r["body"] != first["body"] and r["parent"] != first["parent"]
    ]
    return [first, max(rest, key=quality)] if rest else [first]


def draw(families):
    ordered = sorted(families)
    demand(
        len(set(ordered)) == len(ordered) and set(ordered) <= set(PANEL),
        "invalid sample universe",
    )
    return (
        ordered
        if len(ordered) <= 20
        else sorted(random.Random(7120719).sample(ordered, 20))
    )


def classify(new, parent, scope):
    if scope != "OPEN":
        return scope
    rows = [r for r in new if r["parent"] == parent]
    if not rows:
        return {L: "NO_ALIGNED_STATEMENT", I: "NO_LITERAL_NAME_GAP"}[parent]
    if any(r["eligible"] == "1" for r in rows):
        return "QUALIFIED"
    return "PROOF_OR_GATE" if all(r["gain"] == U for r in rows) else "VISIBLE_VETO"


def reconstruct(groups, scope):
    result = []
    for fam in sorted(groups):
        rows = groups[fam]
        original = [x for x in rows if x["method"] == "ORIGINAL"]
        demand(len(original) == 1 and original[0]["body"] == "B0", "original")
        new = [r for r in rows if r["route"] == "RESEARCH"]
        generated = [
            r for r in rows if r["generated"] == "1" and r["route"] != "CONTROL"
        ]
        admitted = [r for r in rows if r["eligible"] == "1"]
        chosen = {x["parent"]: x["ordinal"] for x in pair(admitted)}
        result.append(
            {
                "family": fam,
                "original": original[0]["ordinal"],
                "prior_slots": len(rows) - len(new),
                "prior_qualified": sum(bit(x["old_eligible"]) for x in rows),
                "generated": len(generated),
                "generated_parents": len({x["parent"] for x in generated}),
                "new_edits": len(new),
                "distinct_edits": len({x["body"] for x in generated}),
                "qualified": len(admitted),
                "parents": len({x["parent"] for x in admitted}),
                "distinct_qualified": len({x["body"] for x in admitted}),
                "visible_gain": sum(number(x["gain"]) > 0 for x in admitted),
                "visible_changed": sum(
                    number(x["changed_inputs"]) > 0 for x in admitted
                ),
                "lead": chosen.get(L, U),
                "index": chosen.get(I, U),
                "opportunity": int(len(chosen) == 2),
                "scope": scope[fam],
                "lead_stage": classify(new, L, scope[fam]),
                "index_stage": classify(new, I, scope[fam]),
            }
        )
    sample = draw([x["family"] for x in result if x["opportunity"]])
    for f in result:
        f["sampled"] = int(f["family"] in sample)
        if f["opportunity"]:
            f["status"] = "LOCKED" if f["sampled"] else "UNSAMPLED"
        else:
            f["status"] = (
                "NO_CROSS_PARENT_PAIR" if f["qualified"] else "NO_QUALIFIED_EDIT"
            )
    return result, sample


def counts(group):
    return {
        "rows": len(group),
        "families": len({x["family"] for x in group}),
        "unique_bodies": len({(x["family"], x["body"]) for x in group}),
        "parent": Counter(x["parent"] for x in group),
        "reasons_overlap": Counter(
            tag for x in group for tag in x["reason"].split("|")
        ),
    }


def totals(groups, families, sample):
    rows = [item for group in groups.values() for item in group]
    adapters = [x for x in rows if x["route"] == "RESEARCH"]
    admitted = [x for x in rows if x["eligible"] == "1"]

    def distribution(field):
        return Counter(f[field] for f in families)

    def at_least(field, n=1):
        return sum(f[field] >= n for f in families)

    parents = {p: {x["family"] for x in adapters if x["parent"] == p} for p in (L, I)}
    return {
        "version": "core007-collection-v1",
        "families": len(groups),
        "scope": distribution("scope"),
        "original_slots": sum(x["method"] == "ORIGINAL" for x in rows),
        "prior_slots": len(rows) - len(adapters),
        "old_qualified": counts([x for x in rows if x["old_eligible"] == "1"]),
        "short_edits": counts(adapters),
        "qualified": counts(admitted),
        "new_qualified": counts([x for x in adapters if x["eligible"] == "1"]),
        "lead_stage": distribution("lead_stage"),
        "index_stage": distribution("index_stage"),
        "changed_visible_families": at_least("visible_changed"),
        "gained_visible_families": at_least("visible_gain"),
        "new_cross_parent_generated": len(parents[L] & parents[I]),
        "registered_executions": 0,
        "generated_multiple_parents": at_least("generated_parents", 2),
        "qualified_families": at_least("qualified"),
        "qualified_multiple_bodies": at_least("distinct_qualified", 2),
        "opportunities": at_least("opportunity"),
        "sample": sample,
        "slots": 3 * len(sample),
        "true_holdout": False,
        "approval": False,
        "delivery": "NOT_RUN",
    }


def check_tables(baseline, offers, details, families, summary):
    groups = inspect_offers(offers, details, baseline)
    derived, sample = reconstruct(groups, baseline[3])
    demand(
        families == [{k: str(v) for k, v in x.items()} for x in derived],
        "family projection or roster",
    )
    expected = totals(groups, derived, sample)
    demand(
        json.dumps(expected, sort_keys=True) == json.dumps(summary, sort_keys=True),
        "selection totals or type drift",
    )
    return {
        "families": len(derived),
        "prior_slots": expected["prior_slots"],
        "offers": len(offers),
        "visible_rows": len(details),
        "scope": expected["scope"],
        "old_qualified": expected["old_qualified"]["rows"],
        "new_rows": expected["short_edits"]["rows"],
        "new_bodies": expected["short_edits"]["unique_bodies"],
        "new_cross_parent_generated": expected["new_cross_parent_generated"],
        "qualified": expected["qualified"]["rows"],
        "opportunities": expected["opportunities"],
        "sample": sample,
        "slots": expected["slots"],
        "raw_material_verified": False,
        "private_seal_verified": False,
    }


def check():
    attest()
    result = check_tables(
        prior(),
        rows(AREA + "offers.csv", OFFERS),
        rows(AREA + "visible.csv", DETAIL),
        rows(AREA + "families.csv", FAMILIES),
        obj(AREA + "selection.json"),
    )
    # Snapshot equality is checked *after* the independent arithmetic.
    sources = (
        "offers.csv",
        "visible.csv",
        "families.csv",
        "selection.json",
        "selection_pin.json",
    )
    demand(
        hashlib.sha256(b"".join(hashfile(AREA + name) for name in sources)).digest()
        == bytes(PUBLIC_SNAPSHOT),
        "frozen public projection",
    )
    return result


if __name__ == "__main__":
    print(json.dumps(check(), ensure_ascii=False, indent=2))
