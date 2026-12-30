"""Read-only recovery of the first-round evidence, including pre-review raw arms."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from geo.application.unified_competition import (
    CONTROLS,
    Candidate,
    Context,
    explain_decision,
    replay,
)
from geo.studio.bt5_gateway import fingerprint
from scripts.geo001_recount import (
    HUB,
    OUT,
    ROOT,
    digest,
    local_recount,
    read,
    require,
    rows,
    verify_inputs,
    write,
)
from scripts.review001_trial import choose
from scripts.review001_verify import IDS, checked
from scripts.run_geo001_round1 import save

R2 = ROOT / "research/results/geo001-round2"
EXT = ROOT / "research/results/core-research006"


def material(panel, receipts):
    data = verify_inputs(panel)
    require(
        [x["id"] for x in data] == list(IDS)
        and all(
            set(x) == {"id", "text", "questions"} and len(x["questions"]) == 2
            for x in data
        ),
        "visible input only",
    )
    receipt = read(receipts)
    require([x["family"] for x in receipt] == list(IDS), "receipt family set")
    public = rows(OUT / "pool.csv")
    old = {(r["family"], int(r["ordinal"])): r for r in public}
    require(len(public) == len(old) == 915, "duplicate ID")
    groups = {}
    for d, group in zip(data, receipt, strict=True):
        k = d["id"]
        c = Context(d["text"], tuple(d["questions"]))
        records = [
            Candidate.model_validate_json(json.dumps(x)) for x in group["records"]
        ]
        require(
            len({x.candidate_id for x in records}) == len(records), "duplicate identity"
        )
        items = []
        for ordinal, x in enumerate(sorted(records, key=lambda x: x.candidate_id)):
            r = old.pop((k, ordinal))
            require(
                x.query_cluster_id == fingerprint(c.questions)
                and (
                    r["method"],
                    r["strategy"],
                    r["operation"],
                    r["generated"],
                    r["gate"],
                    r["score"],
                    r["choice"],
                    r["reason"],
                    int(r["cost"]),
                )
                == (
                    x.method,
                    x.strategy_id,
                    "|".join(x.operation_ids),
                    x.generation_status,
                    x.verification_status,
                    "" if x.score is None else str(x.score),
                    x.selection_status,
                    x.fallback_reason or "",
                    x.cost,
                ),
                "public/private linkage",
            )
            body = replay(c.source, x)
            require(replay(body, x, True) == c.source, "reverse")
            items.append(x)
        groups[k] = c, items
    require(not old, "missing receipt")
    return data, groups


def historical(panel, cache, receipts):
    data, groups = material(panel, receipts)
    old = checked(rows(HUB / "ledger.csv"))
    cfg = read(panel / "decision-config.json")
    control = read(panel / "control-lock.json")
    selected = read(panel / "decisions.json")
    require(
        all(digest(panel / name) == h for name, h in cfg["seals"].items()), "seal drift"
    )
    drift = [name for name, h in cfg["files"].items() if digest(ROOT / name) != h]
    require(set(drift) <= {"src/geo/studio/bt5_workbench.py"}, "additional file drift")
    output = []
    cross = defaultdict(set)
    identities = []
    family_rollup = []
    for d in data:
        k = d["id"]
        path = cache / "control" / (k + ".json")
        draft = cache / "selected" / (k + ".json")
        require(
            digest(path) == control[k] and digest(draft) == selected[k], "control drift"
        )
        ctrl = read(path)
        legacy = read(draft)
        require(legacy["key"] == fingerprint([d, cfg, ctrl]), "frozen configuration")
        chosen = legacy["rows"]
        rebuilt = choose(d, ctrl)
        c, items = groups[k]
        generated = explain_decision(
            c, geo={z: ctrl[z] for z in ("text", "tokens", "status")}
        )
        require(
            sorted(generated["candidates"], key=lambda r: r.candidate_id) == items,
            "first-round candidate or gate drift " + k,
        )
        require(
            sum(x.selection_status in ("SELECTED", "NO_OP") for x in items) == 1,
            "winner",
        )
        index = {}
        for i, x in enumerate(items):
            t = replay(c.source, x)
            if x.generation_status == "SUCCESS":
                cross[x.output_digest].add(k)
                body = index.setdefault(t, len(index))
            else:
                body = "UNKNOWN"
            identities.append(
                {
                    "family": k,
                    "ordinal": i,
                    "arm_id": x.method if x.method in CONTROLS else "STRATEGY",
                    "body_id": body,
                    "strategy": x.strategy_id,
                    "method": x.method,
                    "eligible": int(x.score is not None and x.method not in CONTROLS),
                    "actual_change": int(t != c.source),
                    "technical_retention": "NOT_RUN",
                    "delivery": "NOT_RUN",
                }
            )
        for a, t in chosen.items():
            r = old[k, a, "raw"]
            require(
                t["method"] == r["method"]
                and t["state"] == r["state"]
                and int(t["changed"]) == int(r["changed"]),
                "ledger binding",
            )
            output.append(
                {
                    "family": k,
                    "arm": a,
                    "method": r["method"],
                    "body_equal": int(t["text"] == rebuilt[a]["text"]),
                    "state_equal": int(t["state"] == rebuilt[a]["state"]),
                    "fields_drift": "|".join(
                        sorted(
                            key
                            for key in set(t) | set(rebuilt[a])
                            if t.get(key) != rebuilt[a].get(key)
                        )
                    )
                    or "NONE",
                }
            )
        family_rollup.append(
            {
                "family": k,
                "all_bodies": len(index),
                "proposal_bodies": len(
                    {x.output_digest for x in items if x.method not in CONTROLS}
                ),
                "scorable_bodies": len(
                    {
                        x.output_digest
                        for x in items
                        if x.method not in CONTROLS and x.score is not None
                    }
                ),
            }
        )
    bits = local_recount(panel, cache)
    require(
        [{k: str(v) for k, v in x.items()} for x in bits]
        == rows(OUT / "quote_bits.csv"),
        "answer drift",
    )
    require(
        not any(len(v) > 1 for v in cross.values()), "body overlap between families"
    )
    write(R2 / "identities.csv", identities)
    write(R2 / "legacy_check.csv", output)
    write(R2 / "body_counts.csv", family_rollup)
    snapshot = baseline()
    snapshot.update(
        drift=drift,
        recompiled_legacy=Counter(r["fields_drift"] for r in output),
        cross_family_duplicates=0,
        round1_receipts_replayed=len(identities),
    )
    save(R2 / "baseline.json", snapshot)
    print(snapshot)


def baseline():
    by = checked(rows(HUB / "ledger.csv"))
    bits = rows(OUT / "quote_bits.csv")
    require(
        len(bits) == len(by) == 2880
        and {(r["id"], r["arm"], r["view"]) for r in bits} == by.keys(),
        "ledger cardinality",
    )
    preview = {}
    for b in bits:
        x = by[b["id"], b["arm"], b["view"]]
        if x["observed"] == "1":
            joint = (
                x["correct"] == x["cited"] == b["reference_in_quote"] == "1"
                and x["wrong_source"] == "0"
            )
            require(int(x["strict"]) == int(joint), "strict")
    for arm in ("ORIGINAL", "PICK", "GEO"):
        preview[arm] = {
            m: sum(by[k, arm, "preview"][m] == "1" for k in IDS)
            for m in ("observed", "changed", "correct", "strict")
        }
    identities = rows(R2 / "identities.csv")
    pool = rows(OUT / "pool.csv")
    require(len(identities) == len(pool) == 915, "population")
    grouped = defaultdict(list)
    lookup = {(r["family"], r["ordinal"]): r for r in pool}
    require(len(lookup) == 915, "duplicate ordinal")
    for r in identities:
        x = lookup.pop((r["family"], r["ordinal"]))
        require(
            r["method"] == x["method"]
            and r["strategy"] == x["strategy"]
            and r["arm_id"] == (x["method"] if x["method"] in CONTROLS else "STRATEGY"),
            "role",
        )
        require(
            int(r["eligible"]) == int(x["score"] != "" and x["method"] not in CONTROLS),
            "qualification",
        )
        grouped[r["family"]].append(r)
    require(
        set(grouped) == set(IDS)
        and all(
            all(sum(r["arm_id"] == m for r in g) == 1 for m in CONTROLS)
            for g in grouped.values()
        ),
        "control slots",
    )
    info = {}
    for label in ("all", "eligible"):
        g = {
            k: [
                r
                for r in a
                if r["arm_id"] == "STRATEGY"
                and (label == "all" or r["eligible"] == "1")
            ]
            for k, a in grouped.items()
        }
        parents = {k for k, a in g.items() if len({r["strategy"] for r in a}) > 1}
        bodies = {k for k, a in g.items() if len({r["body_id"] for r in a}) > 1}
        info[label] = {
            "rows": sum(map(len, g.values())),
            "families": sum(bool(a) for a in g.values()),
            "parents_ge2": len(parents),
            "bodies_ge2": len(bodies),
            "both": len(bodies & parents),
            "bodies": sum(len({r["body_id"] for r in a}) for a in g.values()),
        }
    require(
        info["all"]["rows"] == 275 and info["eligible"]["rows"] == 12, "proposal drift"
    )
    return {
        "families": len(grouped),
        "ledger": len(by),
        "preview": preview,
        "proposal": info,
        "control_slots": len(grouped) * len(CONTROLS),
        "strategies": len(rows(OUT / "strategy_coverage.csv")),
        "operations": len(rows(OUT / "operation_coverage.csv")),
    }


if __name__ == "__main__":
    if len(sys.argv) > 1:
        historical(*map(Path, sys.argv[1:]))
    else:
        print(baseline())
