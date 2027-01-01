"""Recompute anonymous GEO-012 cohorts, deduplication, ablations and exposures."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "research/results"
D = ROOT / "core-research012"
B = ROOT / "core-research011"
VERSIONS = ("v1", "v2", "v3", "v4", "v5")
OPS = {"P": "0011", "A": "0002", "D": "0005", "I": "0009", "T": "0007"}
ARMS = {
    "011": (VERSIONS, False),
    "local": (("L",), False),
    "evidence": (("E",), False),
    "verification": (VERSIONS, True),
    "combined": (("E",), True),
    "extract": (("R",), True),
    "focus": (("F",), True),
    "compact": (("G",), True),
    "new_union": (("L", "E", "R", "F", "G"), True),
}


def check(condition, name):
    if not condition:
        raise ValueError(name)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, strict=True))


def key(r):
    return r["family"], r["version"], r["op"]


def count(rows, fields):
    return len({tuple(r[n] for n in fields) for r in rows})


def cohort(data):
    parents = defaultdict(set)
    for r in data:
        parents[r["family"]].add(r["parent"])
    return {
        "rows": len(data),
        "families": len(parents),
        "dual": sum(len(v) > 1 for v in parents.values()),
    }


def original():
    table = [r | {"version": v} for v in VERSIONS for r in read(B / f"offers_{v}.csv")]
    only = [
        r
        for r in table
        if r["all"] == "DEPENDENCY" and r["generated"] == "1" and r["eligible"] == "0"
    ]
    retained = {r["family"] for r in read(B / "matrix.csv") if r["quality"] == "PASS"}
    focus = [r for r in only if int(r["order"]) <= 120 and r["family"] not in retained]
    check(
        len(table) == len({key(r) for r in table}) == 4000
        and sum(int(r["generated"]) for r in table) == 1648,
        "011 ledger",
    )
    check(
        cohort(only) == {"rows": 323, "families": 62, "dual": 55}
        and cohort(focus) == {"rows": 253, "families": 46, "dual": 41},
        "cohort",
    )
    check(retained == {"R090", "R025"}, "prior retained")
    return (
        {key(r): r for r in table},
        {key(r) for r in only},
        {r["family"] for r in focus},
        retained,
    )


def graph_check(order):
    groups = defaultdict(list)
    for r in read(D / "graph.csv"):
        groups[r["family"]].append(r)
    check(list(groups) == list(order), "graph panel")
    links = 0
    for nodes in groups.values():
        edges = set()
        for i, n in enumerate(nodes):
            check(
                i == int(n["node"])
                and int(n["b"]) > int(n["a"]) >= (int(nodes[i - 1]["b"]) if i else 0),
                "sentence offsets",
            )
            if n["edges"] != "NONE":
                for j in map(int, n["edges"].split("|")):
                    check(0 <= j < i, "forward reference")
                    edges.add((i, j))
        links += len(edges)
        for i, n in enumerate(nodes):
            start = end = i
            while True:
                hits = {
                    y
                    for a, b in edges
                    if start <= a <= end or start <= b <= end
                    for y in (a, b)
                }
                if not hits or min(hits) >= start and max(hits) <= end:
                    break
                start, end = min(start, min(hits)), max(end, max(hits))
            check((int(n["lo"]), int(n["hi"])) == (start, end), "minimal closure")
    return groups, links


def audit_check(offers, only, groups):
    rows = read(D / "audit.csv")
    check(len(rows) == len(only) and {key(r) for r in rows} == only, "323 coverage")
    for r in rows:
        check(
            all(r[n] == value for n, value in offers[key(r)].items())
            and r["semantic_gold"] == "UNKNOWN",
            "audit join",
        )
        check(
            int(r["current_alerts"]) == int(r["persisted"]) + int(r["new_alerts"]) > 0
            and int(r["persisted"]) <= int(r["source_alerts"]),
            "alert identity",
        )
        labels = r["signals"].split("|")
        check(
            ("NEW_ALERT" in labels) == bool(int(r["new_alerts"]))
            and ("EXISTING_ALERT" in labels) == bool(int(r["persisted"])),
            "origin",
        )
        if r["lo"] != "UNKNOWN":
            nodes = groups[r["family"]]
            lo, hi = int(r["lo"]), int(r["hi"])
            check(
                int(r["span_end"]) == int(nodes[hi]["b"])
                and int(nodes[lo]["a"]) == int(r["start"]),
                "actual range",
            )
            cut = sum(
                (lo <= int(n["node"]) <= hi) != (lo <= int(j) <= hi)
                for n in nodes
                if n["edges"] != "NONE"
                for j in n["edges"].split("|")
            )
            check(cut == int(r["cross_edges"]), "graph cut")
    return {
        "only": cohort(rows),
        "family_op": count(rows, ["family", "op"]),
        "anchors": count(rows, ["family", "op", "start", "end"]),
        "ranges": count(rows, ["family", "op", "start", "span_end"]),
        "distinct_bodies": count(rows, ["family", "body"]),
        "full_key": count(rows, ["family", "op", "start", "span_end", "body"]),
        "primary": dict(Counter(r["primary"] for r in rows)),
        "flags": dict(Counter(z for r in rows for z in r["signals"].split("|"))),
        "shadow": dict(Counter(r["shadow"] for r in rows)),
        "sources_with_alert": len(
            {r["family"] for r in rows if int(r["source_alerts"])}
        ),
        "new_only": sum(int(r["source_alerts"]) == 0 for r in rows),
        "persistent_only": sum(int(r["new_alerts"]) == 0 for r in rows),
    }


def exposures(order, offers):
    refs = {(r["family"], r["q"]): r for r in read(B / "baseline.csv")}
    controls = read(D / "baseline.csv")
    base = {(r["family"], r["q"]): r for r in controls}
    check(len(controls) == len(base) == 320 and set(base) == set(refs), "320")
    for z, r in base.items():
        check(
            all(
                r[n] == refs[z][n]
                for n in ("present", "rank", "used", "sources", "matched")
            )
            and int(r["matched"]) == int(order[z[0]] <= 120),
            "B",
        )
    seen = {}
    pending = {
        (k, v, o, q)
        for (k, v, o), r in offers.items()
        if r["gate"] == "1" and r["quality"] == "PASS"
        for q in "12"
    }
    pairs = defaultdict(list)
    for r in read(D / "replay.csv"):
        k, v, o = key(r)
        z = k, v, o, r["q"]
        check(z in pending and r["body"] == offers[k, v, o]["body"], "replay join")
        pending.remove(z)
        ctrl = base[k, r["q"]]
        check(
            all(
                r["base_" + a] == ctrl[a]
                for a in ("input", "target", "present", "rank", "used", "sources")
            ),
            "baseline",
        )
        check(r["citation_gain"] == r["semantic_support"] == "UNKNOWN", "no answer")
        change = r["input"] != r["base_input"]
        delta = r["target"] != r["base_target"]
        effective = change and delta and r["present"] == "1"
        check(
            int(r["changed"]) == change
            and int(r["target_changed"]) == delta
            and int(r["effective"]) == effective
            and (r["direct"] != "1" or effective),
            "input",
        )
        check(0 < int(r["used"]) <= 256 and 1 <= int(r["sources"]) <= 5, "pack")
        body = (k, r["body"], r["q"])
        check(seen.setdefault(body, r["input"]) == r["input"], "same text")
        pairs[k, v, o].append(r)
    check(not pending, "missing replay")
    return pairs


def compete(group):
    return int(
        any(
            x["body"] != y["body"]
            and x["parent"] != y["parent"]
            and x["structure"] != y["structure"]
            for i, x in enumerate(group)
            for y in group[i + 1 :]
        )
    )


def validate_details(offers, groups):
    data = read(D / "alerts.csv")
    rows = {key(r): r for r in read(D / "audit.csv")}
    linked = defaultdict(list)
    for r in data:
        item = rows[key(r)]
        node = groups[r["family"]][int(r["node"])]
        inside = int(item["closure_start"]) <= int(node["a"]) < int(item["closure_end"])
        check(
            r["origin"] in ("SOURCE", "NEW_ALERT")
            and r["region"] == ("INSIDE" if inside else "OUTSIDE")
            and r["body"] == item["body"]
            and r["semantic_gold"] == "UNKNOWN",
            "region",
        )
        check(
            r["start"] == node["a"]
            and r["end"] == node["b"]
            and r["status"] == node["status"]
            and int(r["has_edge"]) == (node["edges"] != "NONE"),
            "alert node",
        )
        linked[key(r)].append(r)
    for z, row in rows.items():
        alerts = linked[z]
        check(
            [u["node"] for u in alerts] == row["alerts_at"].split("|")
            and len(alerts) == int(row["current_alerts"])
            and sum(u["origin"] == "SOURCE" for u in alerts) == int(row["persisted"]),
            "all alerts",
        )
    mut = read(D / "mutations.csv")
    expected = {
        r["body"]
        for r in offers.values()
        if r["version"] not in VERSIONS and r["shadow"] == "PASS"
    }
    check(
        len(mut) == count(mut, ["body", "action"])
        and expected == {r["body"] for r in mut if r["action"] == "OUTSIDE"},
        "mutation cohort",
    )
    for r in mut:
        orig = offers[key(r)]
        check(
            r["body"] in expected
            and orig["body"] == r["body"]
            and orig["gate"] == r["current_gate"]
            and r["data"] == "PANEL_MUTATION"
            and int(r["detected"]) == (r["observed"] != "PASS"),
            "mutation label",
        )
    return {
        "alerts": len(data),
        "regions": dict(Counter(r["region"] for r in data)),
        "origin": dict(Counter(r["origin"] for r in data)),
        "mutated_bodies": len(expected),
        "mutations": len(mut),
        "detected": sum(int(r["detected"]) for r in mut),
        "types": dict(Counter(r["action"] for r in mut)),
    }


def competing_inputs(admitted, pairs):
    for i, x in enumerate(admitted):
        for y in admitted[i + 1 :]:
            if not compete([x, y]):
                continue
            a = {p["q"]: p for p in pairs[key(x)]}
            b = {p["q"]: p for p in pairs[key(y)]}
            if all(
                a[q]["direct"] == b[q]["direct"] == "1"
                and a[q]["anchor_after"] == b[q]["anchor_after"] == "1"
                and a[q]["input"] != b[q]["input"]
                for q in "12"
            ):
                return 1
    return 0


def derive():
    old, only, focus, retained = original()
    order = {
        z["family"]: z["order"]
        for z in json.loads((ROOT / "core-research009/lock.json").read_text())["order"]
    }
    check(list(order.values()) == list(range(1, 161)), "order")
    groups, links = graph_check(order)
    table = read(D / "offers.csv")
    offers = {}
    by = defaultdict(list)
    for expected, r in zip(
        (
            (k, v, op)
            for k in order
            for v in (*VERSIONS, "L", "E", "R", "F", "G")
            for op in OPS
        ),
        table,
        strict=True,
    ):
        k, v, op = key(r)
        check(
            expected == key(r)
            and r["parent"] == OPS[op]
            and int(r["order"]) == order[k],
            "slot",
        )
        if v in VERSIONS:
            prev = old[expected]
            check(
                all(
                    r[n] == prev[n]
                    for n in ("start", "end", "generated", "cost", "parent")
                )
                and r["gate"] == prev["eligible"]
                and r["reasons"] == prev["all"],
                "prior immutable",
            )
        check(
            int(r["gate"]) == (r["reasons"] == "PASS")
            and int(r["generated"]) == (r["body"] != "NONE")
            and int(r["gate"]) <= int(r["generated"]),
            "gate",
        )
        check((r["shadow"] == "NOT_GENERATED") == (r["body"] == "NONE"), "shadow")
        if r["generated"] == "1" and v not in VERSIONS:
            ns = groups[k]
            i, j = map(int, (r["lo"], r["hi"]))
            check(
                i == int(r["seed"])
                and ns[i]["a"] == r["start"]
                and ns[j]["b"] == r["end"]
                and ns[i]["status"] == "EXPLICIT",
                "anchors",
            )
            check(
                all(
                    int(x["lo"]) >= i
                    and int(x["hi"]) <= j
                    and x["owner"] == ns[i]["owner"]
                    and x["status"] not in ("UNKNOWN", "AMBIGUOUS")
                    for x in ns[i : j + 1]
                ),
                "open evidence",
            )
            if v == "L":
                check(j == i + int(op == "P"), "no expansion")
        by[k].append(r)
        offers[expected] = r
    classes = {}
    reverse = {}
    for r in table:
        if r["generated"] == "0":
            continue
        z = (
            (r["family"], r["start"], r["end"])
            if r["version"] == "F" and r["op"] in "PAD"
            else (r["family"], r["body"])
        )
        check(
            classes.setdefault(z, r["structure"]) == r["structure"]
            and reverse.setdefault(r["structure"], z) == z,
            "structural dedup",
        )
    audit = audit_check(offers, only, groups)
    pairs = exposures(order, offers)
    synthetic = read(D / "synthetic.csv")
    check(
        len({r["case"] for r in synthetic}) == len(synthetic)
        and all(r["data"] == "SYNTHETIC" for r in synthetic),
        "synthetic",
    )
    for r in synthetic:
        expect = r["expected"]
        actual = r["observed"]
        correct = (
            actual != "PASS"
            if expect == "REJECT"
            else actual != "PRESERVED"
            if expect == "CHANGE"
            else actual == expect
        )
        check(int(r["match"]) == correct, "fixture")
    pilot = read(D / "pilot.csv")
    check(
        len(pilot) == 2400
        and {key(r) for r in pilot}
        == {(k, v, op) for k in order for v in "LER" for op in OPS},
        "pilot",
    )
    for r in pilot:
        check(
            int(r["gate"]) == (r["reasons"] == "PASS")
            and int(r["order"]) == order[r["family"]],
            "pilot gate",
        )
    stats = {
        "pilot": {
            v: {
                "generated": sum(
                    int(r["generated"]) for r in pilot if r["version"] == v
                ),
                "gate": sum(int(r["gate"]) for r in pilot if r["version"] == v),
            }
            for v in "LER"
        },
        "audit": audit,
        "details": validate_details(offers, groups),
        "graph": {
            "nodes": sum(map(len, groups.values())),
            "edges": links,
            "status": dict(Counter(n["status"] for ns in groups.values() for n in ns)),
        },
        "synthetic": {
            "cases": len(synthetic),
            "matched": sum(int(r["match"]) for r in synthetic),
        },
        "arms": {},
        "focus": {},
        "pair_vs_011": {},
    }
    families = []
    reasons = {}
    for k, ordinal in order.items():
        oldtexts = {
            r["body"]
            for r in by[k]
            if r["version"] in VERSIONS and r["generated"] == "1"
        }
        for arm, (versions, shadow) in ARMS.items():
            slots = [r for r in by[k] if r["version"] in versions]
            generated = [r for r in slots if r["generated"] == "1"]
            admitted = [
                r
                for r in generated
                if r["gate"] == "1"
                and r["quality"] == "PASS"
                and (not shadow or r["shadow"] == "PASS")
            ]
            running = [p for r in admitted for p in pairs[key(r)]]
            effective = [
                r for r in admitted if any(p["effective"] == "1" for p in pairs[key(r)])
            ]
            direct = [
                r for r in admitted if any(p["direct"] == "1" for p in pairs[key(r)])
            ]
            paired = [
                r for r in admitted if all(p["effective"] == "1" for p in pairs[key(r)])
            ]
            complete = [
                r
                for r in admitted
                if any(p["direct"] == p["anchor_after"] == "1" for p in pairs[key(r)])
            ]
            row = {
                "family": k,
                "order": ordinal,
                "focus": int(k in focus),
                "arm": arm,
                "slots": len(slots),
                "generated": len(generated),
                "unique_generated": count(generated, ["body"]),
                "has_generated": int(bool(generated)),
                "only_dependency": sum(r["reasons"] == "DEPENDENCY" for r in generated),
                "expanded": sum(
                    int(r["hi"]) - int(r["lo"]) > int(r["op"] == "P")
                    for r in generated
                    if r["hi"] != "UNKNOWN"
                ),
                "gate": sum(int(r["gate"]) for r in generated),
                "shadow_pass": sum(r["shadow"] == "PASS" for r in generated),
                "blocked_shadow_pass": sum(
                    r["gate"] == "0" and r["shadow"] == "PASS" for r in generated
                ),
                "gate_shadow_fail": sum(
                    r["gate"] == "1" and r["shadow"] != "PASS" for r in generated
                ),
                "bodies": count(admitted, ["body"]),
                "structures": count(admitted, ["structure"]),
                "novel_bodies": len({r["body"] for r in admitted} - oldtexts),
                "qualified": int(bool(admitted)),
                "new_family": int(bool(admitted) and k not in retained),
                "dual_raw": int(count(admitted, ["parent"]) >= 2),
                "dual": compete(admitted),
                "effective": int(bool(effective)),
                "both_questions": int(bool(paired)),
                "direct": int(bool(direct)),
                "with_evidence": int(bool(complete)),
                "dual_effective": compete(effective),
                "dual_direct": compete(direct),
                "two_distinct_both": competing_inputs(admitted, pairs),
                "dual_different_span": int(
                    any(
                        compete([x, y])
                        and (x["start"], x["end"]) != (y["start"], y["end"])
                        for i, x in enumerate(admitted)
                        for y in admitted[i + 1 :]
                    )
                ),
                "changed_inputs": len(
                    {p["input"] for p in running if p["effective"] == "1"}
                ),
                "direct_inputs": len(
                    {p["input"] for p in running if p["direct"] == "1"}
                ),
                "anchor_loss": len(
                    {
                        (p["body"], p["q"])
                        for p in running
                        if p["anchor_before"] == "1" and p["anchor_after"] == "0"
                    }
                ),
            }
            families.append(row)
    for arm, (versions, _) in ARMS.items():
        data = [r for r in families if r["arm"] == arm]
        for dest, subset in (
            ("arms", data),
            ("focus", [r for r in data if r["focus"]]),
        ):
            stats[dest][arm] = {
                n: sum(r[n] for r in subset)
                for n in data[0]
                if n not in ("arm", "family", "order", "focus")
            }
        reasons[arm] = dict(
            Counter(
                t
                for r in table
                if r["version"] in versions
                for t in r["reasons"].split("|")
            )
        )
        base = [r for r in families if r["arm"] == "011"]
        stats["pair_vs_011"][arm] = {
            n: dict(
                Counter(
                    "gain" if a[n] > b[n] else "loss" if a[n] < b[n] else "tie"
                    for a, b in zip(data, base, strict=True)
                )
            )
            for n in ("qualified", "dual", "effective", "direct")
        }
    stats["reasons"] = reasons
    return families, stats


def verify(export=False):
    fam, stats = derive()
    if export:
        with (D / "families.csv").open("w", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(fam[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(fam)
        (D / "summary.json").write_text(
            json.dumps(stats, indent=2) + "\n", encoding="utf8", newline="\n"
        )
    check(
        read(D / "families.csv") == [{k: str(v) for k, v in r.items()} for r in fam],
        "families",
    )
    check(
        json.loads((D / "summary.json").read_text(encoding="utf8")) == stats, "summary"
    )
    print(
        "Verified",
        stats["audit"]["only"],
        stats["synthetic"],
        stats["arms"]["new_union"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    verify(p.parse_args().export)
