"""Open endpoints only after checking all four immutable decision columns."""

from collections import Counter

from scripts.geo001_recount import HUB, OUT, read, require, rows, write
from scripts.geo006_audit import R2, baseline
from scripts.geo006_decide import UNKNOWN, protocol, replay_table, summarize
from scripts.review001_verify import IDS, checked
from scripts.run_geo001_round1 import pair, save

MEASURES = ("answer_match", "citation_located", "strict")


def audit_table(table):
    checks = {(x["family"], x["ordinal"]): x for x in rows(R2 / "loss_slots.csv")}
    require(len(checks) == len(table) == 915, "audit coverage")
    for r in table:
        k = r["family"], str(r["ordinal"])
        require(k in checks, "duplicate or unknown offer")
        c = checks.pop(k)
        require(
            str(r["shadow"]) == c["eligible_shadow"]
            and str(r["witness"]) == c["proof_present"]
            and r["qualification"] == c["shadow_reason"],
            "independent qualification",
        )
        if r["role"] == "STRATEGY":
            require(c["shadow_operation"] == r["operation"], "operation drift")
        if r["method"] == "FOCUS":
            require(int(r["S0"]) == -int(r["cost"]), "whitespace S0 drift")
    return replay_table(table)


def linked_pair(values, base, identity):
    require(len(identity) == len(values) == len(base), "paired role")
    mask = [i for i, same in enumerate(identity) if not same]
    require(
        all(values[i] == base[i] for i, same in enumerate(identity) if same),
        "shared body cannot have different outcomes",
    )
    record = pair(values, base)
    record["linked_net_bounds"] = pair(
        [values[i] for i in mask], [base[i] for i in mask]
    )["net_bounds"]
    return record


def verify():
    require(read(R2 / "protocol.json") == protocol(), "rules drift")
    table = rows(R2 / "offers.csv")
    picks = audit_table(table)
    require(
        [{k: str(v) for k, v in x.items()} for x in picks] == rows(R2 / "decisions.csv")
        and summarize(picks) == read(R2 / "arms.json"),
        "post-selection change",
    )
    base = read(R2 / "baseline.json")
    require(all(base[k] == v for k, v in baseline().items()), "audit drift")
    q = {(v["family"], v["ordinal"], v["index"]): v for v in read(R2 / "visible.json")}
    require(len(q) == 550 == len(read(R2 / "visible.json")), "visible coverage")
    for r in table:
        if r["role"] != "STRATEGY":
            continue
        items = [q.pop((r["family"], int(r["ordinal"]), i)) for i in (1, 2)]
        if any(x["status"] == "UNKNOWN" for x in items):
            require(
                all(r[m] == UNKNOWN for m in ("score", "S1", "S2", "S3", "S4")),
                "unbound score",
            )
            continue
        for x in items:
            b, a = x["before"], x["after"]
            require(
                x["status"] == "BOUND"
                and x["delta"] == a["visible"] - b["visible"]
                and x["intact_delta"] == a["intact"] - b["intact"]
                and 0 <= a["used"] <= 256
                and 0 <= b["used"] <= 256,
                "input drift",
            )
        require(
            int(r["S3"]) == sum(x["delta"] for x in items)
            and int(r["S4"]) == min(x["delta"] for x in items)
            and int(r["S1"]) == sum(x["intact_delta"] for x in items)
            and abs(float(r["S2"]) - sum(x["rr_delta"] for x in items)) < 1e-10,
            "feature drift",
        )
    require(not q, "extra features")
    return table, picks


def outcomes():
    table, picks = verify()
    historical = checked(rows(HUB / "ledger.csv"))
    paired = rows(R2 / "paired.csv")
    extra = {(r["family"], int(r["ordinal"])): r for r in paired}
    require(
        len(extra) == len(paired) == 21
        and {(r["family"], int(r["ordinal"])) for r in table if r["prior"] == "1"}
        == {k for k, r in extra.items() if r["method"] != "ORIGINAL"},
        "paired population",
    )
    index = {(r["family"], int(r["ordinal"])): r for r in table}
    observed = {}
    for x in paired:
        k = x["family"]
        row = index[k, int(x["ordinal"])]
        require(x["method"] == row["method"], "arm substitution")
        if x["method"] == "ORIGINAL":
            old = historical[k, "ORIGINAL", "raw"]
            require(
                [x[m] for m in MEASURES]
                == [old[m] or UNKNOWN for m in ("correct", "cited", "strict")],
                "original mismatch",
            )
        observed[k, row["body_id"]] = [x[m] for m in MEASURES]
    for r in rows(OUT / "pool.csv"):
        if r["matched"] != "UNOBSERVED":
            k = r["family"]
            b = index[k, int(r["ordinal"])]["body_id"]
            h = historical[k, r["matched"], "preview"]
            values = [h[m] or UNKNOWN for m in ("correct", "cited", "strict")]
            require(
                observed.setdefault((k, b), values) == values,
                "conflicting observations",
            )
    result = []
    for x in picks:
        k = x["family"]
        record = observed.get((k, x["body_id"]), [UNKNOWN] * 3)
        result.append(
            {
                **x,
                **dict(zip(MEASURES, record, strict=True)),
                "claim_support": UNKNOWN,
                "causal": UNKNOWN,
            }
        )
    stats = {}
    for a in "ABCD":
        group = [x for x in result if x["arm_id"] == a]
        stats[a] = {}
        for measure, oldname in zip(
            MEASURES, ("correct", "cited", "strict"), strict=True
        ):
            vals = [x[measure] for x in group]
            total = vals.count("1")
            stats[a][measure] = {
                "ones": total,
                "observed": len(vals) - vals.count(UNKNOWN),
                "bounds": [total, total + vals.count(UNKNOWN)],
                "vs_original": linked_pair(
                    vals,
                    [
                        historical[k, "ORIGINAL", "preview"][oldname] or UNKNOWN
                        for k in IDS
                    ],
                    [not x["changed"] for x in group],
                ),
                "vs_pick": linked_pair(
                    vals,
                    [historical[k, "PICK", "preview"][oldname] or UNKNOWN for k in IDS],
                    [
                        not x["changed"]
                        and historical[x["family"], "PICK", "preview"]["changed"] == "0"
                        for x in group
                    ],
                ),
            }
    stats["qualification_by_score"] = Counter(
        r["scoring"] for r in table if r["shadow"] == "1"
    )
    stats["raw_only"] = Counter(
        r["scoring"] for r in table if r["role"] == "STRATEGY" and r["shadow"] == "0"
    )
    return result, stats


if __name__ == "__main__":
    out, stats = outcomes()
    write(R2 / "outcomes.csv", out)
    save(R2 / "outcomes.json", stats)
    print({k: stats[k]["strict"] for k in "ABCD"})
