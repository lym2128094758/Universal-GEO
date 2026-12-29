"""Replay frozen R1 in isolation. The tables confer no business rights."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from itertools import combinations
from math import comb
from pathlib import Path
from unittest.mock import patch


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def hashfile(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def collect(root, private):
    """CPU only. Capture component results before the composite gate collapses them."""
    from geo.build_strategy import fingerprint
    from geo.studio import core002_patch as core
    from geo.studio.core002_patch import LOCK
    from geo.studio.engine_v3_guard import STALE, question_supported
    from geo.studio.engine_v4 import CARDS, optimize
    from geo.studio.engine_v4_oava import (
        DEPEND,
        LIFE,
        NUMBER,
        QUAL,
        _question,
        relations,
    )

    lock = read(root / "selection-lock.json")
    cfg = read(root / "protocol-v2-r1.json")
    for name, h in cfg["inputs"].items():
        require(hashfile(root / "sealed" / name) == h, name)
    for name, h in read(root / "software.json")["code"].items():
        require(hashfile(Path(name)) == h, name)
    docs = read(root / "sealed/design.json")
    require(
        len(docs) == len(lock) == 260 and set(lock) == {x["id"] for x in docs}, "cohort"
    )
    out = private / "replay-v2"
    out.mkdir(parents=True, exist_ok=True)
    verify = core.verify
    shadow = core.shadow
    for i, doc in enumerate(docs, 1):
        family = doc["id"]
        path = root / "chosen" / (family + ".json")
        require(hashfile(path) == lock[family], family)
        dest = out / path.name
        if dest.exists():
            cached = read(dest)
            require(
                cached["input"] == lock[family]
                and cached["script"] == hashfile(Path(__file__)),
                "stale cache",
            )
            continue
        if (private / "STOP").exists():
            raise RuntimeError("stopped")
        z = read(path)["preview"]
        t = doc["text"]
        qs = doc["questions"]
        require((t, qs) == (z["original"], z["questions"]), family)
        wp = []
        sh = []

        def trace(*args, wp=wp, **kwargs):
            res = verify(*args, **kwargs)
            wp.append((res["status"], sorted({x["code"] for x in res["findings"]})))
            return res

        def trace_shadow(*args, sh=sh, **kwargs):
            res = shadow(*args, **kwargs)
            sh.append(res)
            return res

        with (
            patch.object(core, "verify", trace),
            patch.object(core, "shadow", trace_shadow),
        ):
            run = optimize(t, qs)
        require(z["selected_id"] == run["selected_id"] == "noop", family)
        require(json.loads(json.dumps(run["diagnosis"])) == z["diagnosis"], family)
        items = z["candidates"][1:]
        require(len(items) == len(sh) == len(wp) == len(run["candidates"]) - 1, family)
        rows = []
        for j, (x, r, (w, findings), (s, reason)) in enumerate(
            zip(items, run["candidates"][1:], wp, sh, strict=True)
        ):
            require(json.loads(json.dumps(r)) == x, (family, j))
            op = x["id"]
            v = x["text"]
            spans = x["ranges"]
            targets = x["targets"]
            proof = x["proof"]
            parts = [t[a:b] for a, b in spans]
            why = sorted(set(proof["reasons"]))
            require(w == "PASS" if x["wp13"] else w != "PASS", family)
            require((w == "PASS" and s == "PASS") == (x["gate"] == "PASS"), family)
            require(reason == x["gate_reason"], family)
            # A reconstructed byte patch tests reversibility, not semantic safety.
            p = {
                "before": t,
                "after": v,
                "bytes": [0, len(t.encode())],
                "allowed": [0, len(t.encode())],
                "version": fingerprint(t),
                "before_sha256": fingerprint(t),
                "after_sha256": fingerprint(v),
            }
            forward = core.replay(t, p) == v
            reverse = core.replay(v, p, undo=True) == t
            anchors = all(
                y["evidence"] and t[slice(*y["span"])] == y["evidence"]
                for y in z["diagnosis"]
            )
            known = op in CARDS
            # 05/06 are partial diagnostics, not historical independent gates.
            subject = (
                "EXPLICIT_SPAN"
                if all(any(y["subject"] for y in relations(part)) for part in parts)
                else "UNKNOWN"
            )
            if targets:
                subject = (
                    "UNPROVEN"
                    if "QUERY_PREMISE" in why or "INCOMPLETE_SOURCE_RANGE" in why
                    else "RULE_MATCH"
                )
            preserved = all(part in v for part in parts)
            tokens = [val for part in parts for val in LOCK.findall(part)]
            qual = (
                "MISSING"
                if not preserved and tokens
                else "IN_SPAN"
                if tokens
                else "NO_MARKER"
            )
            detail = []
            if op == "E06":
                q = targets[0]
                e = parts[0]
                premise = _question(q, e)
                if "INCOMPLETE_SOURCE_RANGE" not in why:
                    require(premise == ("QUERY_PREMISE" not in why), family)
                detail = [
                    int(b)
                    for b in (
                        "INCOMPLETE_SOURCE_RANGE" not in why,
                        q.endswith(("？", "?")),
                        question_supported(q, e),
                        premise,
                        LIFE.search(e) is not None,
                        STALE.search(e) is not None,
                        bool(LIFE.search(t) or STALE.search(t)),
                        bool(DEPEND.search(e)),
                        bool(QUAL.search(e)),
                        bool(NUMBER.search(e)),
                    )
                ]
            fields = [
                bool(t),
                bool(z["diagnosis"]),
                len(qs) == len(z["diagnosis"]),
                bool(parts) and all(parts),
                subject,
                qual,
                True,
                known,
                all(0 <= a < b <= len(t) for a, b in spans),
                v != t,
                forward,
                reverse,
                proof["state"] == "AUTO_PASS",
                w == "PASS",
                x["gate"] == "PASS",
                "RESEARCH_ONLY",
                not z["blocked"],
                anchors,
                x["cost"] <= 2,
                x["scores"][0] >= 0,
                min(x["scores"][1:]) >= 0,
                x["eligible"] and min(x["scores"]) >= 0,
                z["selected_id"] == op,
                x["eligible"] and min(x["scores"]) >= 0,
                x["authorized_for_save"],
                "NOT_OBSERVED",
            ]
            row = dict(
                family=family,
                idx=j,
                sector=doc["sector"],
                operation=op,
                **{
                    f"s{k:02}": int(b) if isinstance(b, bool) else b
                    for k, b in enumerate(fields, 1)
                },
                proof=proof["state"],
                wp=w,
                shadow=s,
                gate=x["gate"],
                oava_reasons="|".join(why),
                wp_reasons="|".join(findings),
                shadow_reason=reason,
                not_rewrite=int(op != "rewrite"),
                valid=int(x["eligible"]),
                main=x["scores"][0],
                aux=x["scores"][1],
                cost=x["cost"],
                parts_preserved=int(preserved),
            )
            rows.append(
                {
                    "row": row,
                    "query": detail,
                    "spans": spans,
                    "source": fingerprint(t),
                    "target": fingerprint(v),
                }
            )
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {
                    "input": lock[family],
                    "script": hashfile(Path(__file__)),
                    "rows": rows,
                },
                ensure_ascii=False,
            ),
            encoding="utf8",
        )
        tmp.replace(dest)
        if i % 10 == 0:
            print(i, flush=True)


if __name__ == "__main__" and sys.argv[1] == "collect":
    collect(*map(Path, sys.argv[2:]))
# COUNTS BELOW

# Only primitive checks can be intervened upon independently.
CHECKS = (
    "document",
    "proof",
    "wp13",
    "shadow",
    "anchors",
    "cost",
    "typed",
    "changed",
    "main",
    "aux",
)
RESEARCH = ("main", "aux")


def blockers(r):
    flags = (
        int(r["s17"]),
        int(r["s13"]),
        int(r["s14"]),
        r["shadow"] == "PASS",
        int(r["s18"]),
        int(r["s19"]),
        int(r["not_rewrite"]),
        int(r["s10"]),
        int(r["s20"]),
        int(r["s21"]),
    )
    return frozenset(k for k, v in zip(CHECKS, flags, strict=True) if not v)


def names(items):
    return "|".join(x for x in CHECKS if x in items)


def write(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def load(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def baseline(base):
    old = load(base / "oava-conflicts.csv")
    require(
        len(old) == len({(x["family"], x["idx"]) for x in old}) == 2253, "older panel"
    )
    counts = Counter()
    for x in old:
        a = x["wp13"] == "PASS"
        b = x["shadow"] == "PROVED"
        c = x["oava"] == "AUTO_PASS"
        require(int(x["joint"]) == int(a and b), "old joint")
        counts.update(
            {
                "wp": a,
                "struct": b,
                "joint": a and b,
                "oava": c,
                "new": c and not (a and b),
                "demoted": (a and b) and not c,
            }
        )
    require(tuple(counts.values()) == (382, 943, 21, 643, 627, 5), "old totals")
    groups = defaultdict(dict)
    for r in load(base / "trial-scores.csv"):
        if r["queue"] != "main" or r["model"] != "qwen25_15b":
            continue
        g = groups[r["role"], r["family"]]
        require(r["arm"] not in g, "duplicate outcome")
        g[r["arm"]] = r

    def totals(role):
        by = [g for (k, _), g in groups.items() if k == role]
        arms = {
            a: [
                sum(int(g[a][m]) for g in by)
                for m in ("correct", "adopted", "hit", "changed")
            ]
            for a in ("A0", "A3", "V4")
        }
        diff = [int(g["V4"]["adopted"]) - int(g["A3"]["adopted"]) for g in by]
        w, l = diff.count(1), diff.count(-1)
        return {
            "n": len(by),
            "totals": arms,
            "win": w,
            "loss": l,
            "tie": diff.count(0),
            "p": min(
                1, 2 * sum(comb(w + l, i) for i in range(min(w, l) + 1)) / 2 ** (w + l)
            ),
            "oracle_all": sum(max(int(x["adopted"]) for x in g.values()) for g in by),
            "oracle_common": sum(
                max(
                    int(x["adopted"])
                    for a, x in g.items()
                    if a.startswith("common-") or a == "A0"
                )
                for g in by
            ),
        }

    primary = totals("0")
    secondary = totals("1")
    require(
        primary["totals"]
        == {"A0": [74, 28, 116, 0], "A3": [88, 40, 164, 218], "V4": [74, 28, 116, 0]},
        "primary endpoints",
    )
    return {"older": counts, "primary": primary, "secondary": secondary}


def summarize(rows):
    entries = [(r, blockers(r)) for r in rows]
    sets = Counter(b for _, b in entries)
    marg = []
    for k in CHECKS:
        marg.append(
            {
                "check": k,
                "failed": sum(k in b for _, b in entries),
                "sole": sets[frozenset([k])],
                "first": sum(
                    next((c for c in CHECKS if c in b), None) == k for _, b in entries
                ),
                "reverse_first": sum(
                    next((c for c in reversed(CHECKS) if c in b), None) == k
                    for _, b in entries
                ),
            }
        )
    pairs = []
    for a, b in combinations(CHECKS, 2):
        n10 = sum(a in bs and b not in bs for _, bs in entries)
        n01 = sum(a not in bs and b in bs for _, bs in entries)
        n11 = sum(a in bs and b in bs for _, bs in entries)
        pairs.append(
            {
                "a": a,
                "b": b,
                "both_fail": n11,
                "a_only": n10,
                "b_only": n01,
                "both_pass": len(rows) - n10 - n01 - n11,
            }
        )
    bounds = []
    active = tuple(k for k in CHECKS if any(k in b for b in sets))
    for size in range(1, min(3, len(active)) + 1):
        for keys in combinations(active, size):
            free = set(keys)
            restored = [r for r, b in entries if b and b <= free]
            positive = [r for r in restored if float(r["main"]) + float(r["aux"]) > 0]
            bounds.append(
                {
                    "changes": size,
                    "assumed": names(keys),
                    "candidates": len(restored),
                    "families": len({r["family"] for r in restored}),
                    "positive": len(positive),
                    "positive_families": len({r["family"] for r in positive}),
                    "texts": len({(r["family"], r["text_id"]) for r in restored}),
                    "no_hard_signal": sum(not int(r["hard_signal"]) for r in restored),
                    "grants": 0,
                }
            )
    cuts = [
        {"failures": names(b), "n": n, "minimal": int(not any(x < b for x in sets))}
        for b, n in sets.most_common()
    ]
    return {"checks": marg, "pairs": pairs, "ablation": bounds, "conflicts": cuts}


def detail(rows):
    grouped = defaultdict(list)
    for r in rows:
        for k in ("sector", "operation"):
            grouped[k, r[k]].append(r)
    out = []
    for (key, value), items in sorted(grouped.items()):
        out.append(
            {
                "by": key,
                "value": value,
                "n": len(items),
                "families": len({r["family"] for r in items}),
                "proof_pass": sum(int(r["s13"]) for r in items),
                "wp_pass": sum(int(r["s14"]) for r in items),
                "shadow_pass": sum(r["shadow"] == "PASS" for r in items),
                "composite_pass": sum(int(r["s15"]) for r in items),
                "gate_block": sum(r["gate"] == "BLOCK" for r in items),
                "not_eligible": sum(not int(r["valid"]) for r in items),
                "nonnegative": sum(int(r["s20"]) and int(r["s21"]) for r in items),
                "ranked": sum(int(r["s22"]) for r in items),
            }
        )
    return out


def publish(private, out):
    rows = []
    qa = []
    keys = [
        "checked",
        "punctuation",
        "legacy_match",
        "premise",
        "life_local",
        "stale_local",
        "time_anywhere",
        "dependent",
        "qualifier",
        "number",
    ]
    paths = sorted((private / "replay-v2").glob("*.json"))
    require(
        len(paths) == 260 and len({read(p)["script"] for p in paths}) == 1,
        "incomplete or mixed runs",
    )
    for p in paths:
        targets = {}
        for info in read(p)["rows"]:
            r = info["row"]
            require(r["family"] == p.stem, "family")
            bs = blockers(r)
            require(
                int(not bs) == r["s22"]
                and int(not bs.difference(RESEARCH)) == r["valid"],
                "recomputed rank",
            )
            r.update(
                blockers=names(bs),
                text_id=targets.setdefault(info["target"], len(targets) + 1),
                incomplete_binding=int("QUERY_PREMISE" in r["oava_reasons"]),
                whole_patch=1,
                hard_signal=int(r["gate"] == "BLOCK" or r["proof"] == "HARD_BLOCK"),
                truth="UNKNOWN",
                approved=0,
            )
            if info["query"]:
                qa.append(
                    dict(
                        family=r["family"],
                        wp=r["wp"],
                        gate=r["gate"],
                        reasons=r["oava_reasons"],
                        **dict(zip(keys, info["query"], strict=True)),
                    )
                )
            rows.append(r)
    require(
        len(rows) == len({(r["family"], r["idx"]) for r in rows}) == 2145
        and len(qa) == 248,
        "cardinality",
    )
    out.mkdir(exist_ok=True, parents=True)
    for key, table in (
        {"matrix": rows, "qa": qa, "strata": detail(rows)} | summarize(rows)
    ).items():
        write(out / ("fix01-" + key + ".csv"), table)
    audit(out)


def audit(out):
    def table(name):
        return load(out / ("fix01-" + name + ".csv"))

    rows = table("matrix")
    require(len(rows) == len({(r["family"], r["idx"]) for r in rows}) == 2145, "matrix")
    for r in rows:
        bs = blockers(r)
        require(
            names(bs) == r["blockers"] and int(not bs) == int(r["s22"]) == 0, "rank"
        )
        require(
            (r["shadow"] == "PASS" and r["wp"] == "PASS")
            == (r["gate"] == "PASS")
            == bool(int(r["s15"])),
            "gate",
        )
        require(
            not any(int(r[k]) for k in ("approved", "s23", "s24", "s25", "valid")),
            "rights",
        )
        require(
            (r["proof"] == "AUTO_PASS") == bool(int(r["s13"]))
            and (r["wp"] == "PASS") == bool(int(r["s14"])),
            "typed",
        )
        require(
            (float(r["main"]) >= 0) == bool(int(r["s20"]))
            and (float(r["aux"]) >= 0) == bool(int(r["s21"])),
            "proxy",
        )
    for key, values in ({"strata": detail(rows)} | summarize(rows)).items():
        require(table(key) == [{k: str(v) for k, v in x.items()} for x in values], key)
    result = baseline(out.parent / "engine-v4")
    qa = table("qa")
    lookup = {r["family"]: r["oava_reasons"] for r in rows if r["operation"] == "E06"}
    require(
        len(qa) == len(lookup) == 248
        and {r["family"] for r in qa} == set(lookup)
        and all(lookup[r["family"]] == r["reasons"] for r in qa),
        "QA",
    )
    require(
        sum("QUERY_PREMISE" in r["reasons"] for r in qa) == 246
        and sum("VALIDITY_UNCERTAIN" in r["reasons"] for r in qa) == 132,
        "QA causes",
    )
    print(json.dumps(result, ensure_ascii=False))
    return result


if __name__ == "__main__" and sys.argv[1] == "publish":
    publish(*map(Path, sys.argv[2:]))
if __name__ == "__main__" and sys.argv[1] == "audit":
    audit(Path(sys.argv[2]))
