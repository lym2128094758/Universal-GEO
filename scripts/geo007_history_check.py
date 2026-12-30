"""Standalone standard-library recount of the GEO006 -> GEO007 anonymous view."""

import csv
import json
import re
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R2 = ROOT / "research/results/geo001-round2"
OUT = R2.parent / "core-research007"
LEDGER = ROOT / "research/review/evidence-edit001/ledger.csv"
IDS = tuple(f"R{i:03}" for i in range(1, 161))
VERSION = "GEO006_GE02_256_answer-1_bt5.1_320"
V1 = "geo006-1"
V2 = "explicit-independent-seams-v2"
# Pins only three anonymous public CSV tables, never original material.
PUBLIC_INPUTS = bytes(
    [
        106,
        84,
        147,
        79,
        86,
        235,
        203,
        191,
        80,
        185,
        96,
        123,
        192,
        134,
        108,
        254,
        158,
        148,
        150,
        249,
        156,
        70,
        35,
        17,
        154,
        83,
        106,
        236,
        45,
        151,
        20,
        58,
    ]
)
METRICS = ("answer_match", "citation_located", "strict")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def strings(r):
    return {k: str(v) for k, v in r.items()}


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        require(
            len(reader.fieldnames) == len(set(reader.fieldnames)), "duplicate column"
        )
        items = list(reader)
        require(
            all(None not in r and None not in r.values() for r in items),
            "malformed CSV",
        )
        return items


def index(items, *keys):
    by = {}
    for r in items:
        k = tuple(r[x] for x in keys)
        require(k not in by, "duplicate key")
        by[k] = r
    return by


def select(group, arm, gate):
    """Recompute winners from flags, no calls to the original selector or its summaries."""
    (orig,) = [x for x in group if x["role"] == "ORIGINAL"]
    eligible = [x for x in group if x["role"] == "STRATEGY" and gate(x)]
    metric = "S0" if arm in "AC" else "score"
    scored = [x for x in eligible if x[metric] != "UNKNOWN"]
    positive = [x for x in scored if float(x[metric]) > 0]
    best = min(
        positive,
        key=lambda x: (-float(x[metric]), int(x["cost"]), int(x["ordinal"])),
        default=orig,
    )
    parents = {
        x["strategy"] for x in scored if x["operation"] != "RESEARCH_SENTENCE_SPLIT"
    }
    return strings(
        {
            **{
                k: best[k]
                for k in ("family", "ordinal", "body_id", "method", "operation")
            },
            "arm_id": arm,
            "score": best[metric],
            "reason": "POSITIVE"
            if positive
            else "NO_ELIGIBLE"
            if not eligible
            else "NO_GAIN"
            if scored
            else "UNKNOWN",
            "eligible": len(eligible),
            "scored": len(scored),
            "parents": len(parents),
            "mechanisms": len(parents)
            + int(any(x["operation"] == "RESEARCH_SENTENCE_SPLIT" for x in scored)),
            "bodies": len({x["body_id"] for x in scored}),
            "positive": len(positive),
            "changed": int(best is not orig),
            "technical": "NOT_RUN",
            "delivery": "NOT_RUN",
        }
    )


def validate_observations(items, offers, paired, ledger):
    by = index(items, "family", "ordinal")
    expected = {
        k for k, r in offers.items() if r["prior"] == "1" or r["method"] == "ORIGINAL"
    }
    require(set(by) == expected and len(by) == 172, "observation keys")
    requests = {}
    observations = {}
    for key, x in by.items():
        k, _i = key
        r = offers[key]
        require(
            x["config"] == VERSION
            and x["method"] == r["method"]
            and x["body_id"] == r["body_id"],
            "observation version or method",
        )
        links = x["source_map"].split("|")
        require(
            1 <= len(links)
            and all(
                re.fullmatch(f"S{n}=[TC][0-9]+", link)
                for n, link in enumerate(links, 1)
            )
            and len({link.split("=")[1] for link in links}) == len(links)
            and 0 < int(x["used"]) <= 256,
            "invalid source map",
        )
        require(
            x["reply"] in ("complete", "incomplete")
            and (x["answer"] == "UNKNOWN") == (x["reply"] != "complete"),
            "observation status",
        )
        state = (k, x["observation"], x["answer"], x["reply"], x["used"], x["config"])
        require(
            requests.setdefault(x["request"], state) == state
            and observations.setdefault(x["observation"], x["request"]) == x["request"],
            "observation collision",
        )
        if x["method"] == "ORIGINAL":
            y = ledger[k, "ORIGINAL", "preview"]
            require(
                y["reply"] == x["reply"]
                and y["used"] == x["used"]
                and all(
                    (y[z] or "UNKNOWN") == x[m]
                    for m, z in zip(
                        METRICS, ("correct", "cited", "strict"), strict=True
                    )
                ),
                "original endpoint drift",
            )
        if key in paired:
            y = paired[key]
            require(
                y["method"] == x["method"]
                and y["context_tokens"] == x["used"]
                and y["status"] == x["reply"]
                and all(y[m] == x[m] for m in METRICS),
                "paired observation drift",
            )
    require(len(requests) == len(observations) == 169, "request denominator")
    return by


def qualify(offers, guard):
    require(set(offers) == set(guard) and len(offers) == 915, "guard keys")
    removed = []
    for key, r in offers.items():
        x = guard[key]
        require(
            x["rule"] == V2
            and x["before"] == r["shadow"]
            and x["after"] == r["prior"]
            and x["after"] <= x["before"],
            "eligibility version drift",
        )
        if x["before"] != x["after"]:
            require(
                r["method"] == "FOCUS" and x["reason"] == "SUBJECT_BOUNDARY_UNPROVEN",
                "unexpected exclusion",
            )
            removed.append(
                {
                    "family": key[0],
                    "ordinal": key[1],
                    "before": x["before"],
                    "after": x["after"],
                    "reason": x["reason"],
                }
            )
    require(len(removed) == 15, "exclusion denominator")
    return removed


def joined(offers, guard, old, new, outcomes, obs):
    require(
        set(old) == set(new) == set(outcomes) == {(k, a) for k in IDS for a in "ABCD"},
        "arm keys",
    )
    grouped = defaultdict(list)
    for r in offers.values():
        grouped[r["family"]].append(r)
    output = []
    for k in IDS:
        for a in "ABCD":
            x = old[k, a]
            y = new[k, a]
            z = outcomes[k, a]
            for phase, r in (("v1", x), ("v2", y)):

                def active(o, a=a, phase=phase):
                    if a in "AB":
                        return int(o["prior"])
                    return int(
                        guard[o["family"], o["ordinal"]][
                            "before" if phase == "v1" else "after"
                        ]
                    )

                require(
                    select(grouped[k], a, active) == r, "selection version mismatch"
                )
            require(
                all(x[f] == z[f] for f in x)
                and all(
                    x[f] == y[f]
                    for f in ("body_id", "ordinal", "method", "operation", "changed")
                ),
                "winner drift",
            )
            w = obs[k, x["ordinal"]]
            require(
                all(w[m] == z[m] for m in METRICS)
                and z["claim_support"] == z["causal"] == "UNKNOWN",
                "wrong observation",
            )
            output.append(
                {
                    "family": k,
                    "arm_id": a,
                    "v1": V1,
                    "v2": V2,
                    **{
                        f"{stage}_{m}": row[m]
                        for stage, row in (("v1", x), ("v2", y))
                        for m in ("eligible", "scored", "reason")
                    },
                    **{m: x[m] for m in ("ordinal", "method", "body_id", "changed")},
                    **{
                        m: w[m]
                        for m in (
                            "config",
                            "source_map",
                            "request",
                            "observation",
                            "reply",
                            *METRICS,
                        )
                    },
                    "claim_support": "UNKNOWN",
                    "causal": "UNKNOWN",
                }
            )
    return output


def diagnostic(paired, obs, offers, joint):
    cls = index(rows(R2 / "paired_requests.csv"), "family", "ordinal")
    delta = index(rows(R2 / "paired_deltas.csv"), "family", "ordinal")
    eligible = {k for k, r in offers.items() if r["prior"] == "1"}
    families = sorted({k for k, _ in eligible})
    base = {
        k for k, x in offers.items() if x["method"] == "ORIGINAL" and k[0] in families
    }
    require(
        set(paired) == set(cls) == eligible | base
        and set(delta) == eligible
        and len(base) == 9,
        "diagnostic keys",
    )
    result = []
    for k in families:
        (root,) = [o for o in base if o[0] == k]
        edits = sorted(o for o in eligible if o[0] == k)
        sample = [root, *edits]
        request_ids = {}
        for key in sample:
            r = obs[key]
            cat = request_ids.setdefault(r["request"], len(request_ids))
            require(
                str(cat) == cls[key]["request_class"]
                and str(int(not cat)) == cls[key]["same_as_original"],
                "request identity drift",
            )
        result_row = {
            "family": k,
            "edits": len(edits),
            "requests": len(request_ids),
            "same_input": sum(obs[j]["request"] == obs[root]["request"] for j in edits),
            "different_input_same_answer": sum(
                obs[j]["request"] != obs[root]["request"]
                and obs[j]["answer"] == obs[root]["answer"]
                for j in edits
            ),
            "parents": len({offers[j]["strategy"] for j in edits}),
            "selected_edits": len(
                {
                    r["ordinal"]
                    for r in joint
                    if r["family"] == k and r["changed"] == "1"
                }
            ),
        }
        for m in (*METRICS, "source_target"):
            values = []
            for key in edits:
                x, y = paired[key][m], paired[root][m]
                value = "UNKNOWN" if "UNKNOWN" in (x, y) else str(int(x) - int(y))
                require(
                    delta[key][m] == value
                    and delta[key]["method"] == paired[key]["method"],
                    "paired difference",
                )
                values.append(value)
            result_row[m] = (
                "UNKNOWN"
                if "UNKNOWN" in values
                else str(Fraction(sum(map(int, values)), len(values)))
            )
        result.append(strings(result_row))
    return result


def summarize(joint, pairs, paired, obs, removed):
    comparison = {}
    for a in "ABCD":
        arm = [r for r in joint if r["arm_id"] == a]
        baseline = {k: x for (k, _), x in obs.items() if x["method"] == "ORIGINAL"}
        require(
            all(
                x["request"] == baseline[x["family"]]["request"]
                and x["observation"] == baseline[x["family"]]["observation"]
                for x in arm
            ),
            "request identity not established",
        )
        endpoints = {}
        for m in METRICS:
            require(
                all(x[m] == baseline[x["family"]][m] for x in arm), "winner score drift"
            )
            c = Counter(r[m] for r in arm)
            endpoints[m] = {
                "observed": len(arm) - c["UNKNOWN"],
                "ones": c["1"],
                "bounds": [c["1"], c["1"] + c["UNKNOWN"]],
                "wins": 0,
                "losses": 0,
                "ties": len(arm) - c["UNKNOWN"],
                "linked_net_bounds": [0, 0],
            }
        comparison[a] = {
            "families": len(arm),
            "changed": sum(int(x["changed"]) for x in arm),
            "eligible": [
                sum(int(x[v + "_eligible"]) for x in arm) for v in ("v1", "v2")
            ],
            **endpoints,
        }
    changes = {}
    for m in (*METRICS, "source_target"):
        vals = [Fraction(x[m]) for x in pairs if x[m] != "UNKNOWN"]
        changes[m] = {
            "observed": len(vals),
            "wins": sum(v > 0 for v in vals),
            "ties": vals.count(0),
            "losses": sum(v < 0 for v in vals),
            "mean": str(sum(vals) / len(vals)),
        }
    cost = sum(int(x["attempts"]) for x in paired.values())
    require(
        cost == 9
        and len(paired) == 21
        and len({obs[k]["request"] for k in paired}) == 18,
        "pair denominator",
    )
    return {
        "selection": comparison,
        "diagnostic": {
            "slots": len(paired),
            "requests": len({obs[k]["request"] for k in paired}),
            "families": len(pairs),
            "historical_slots": sum(
                x["origin"] == "HISTORICAL" for x in paired.values()
            ),
            "local_attempts_006": cost,
            "local_tokens_006": sum(int(r["new_tokens"]) for r in paired.values()),
            "local_seconds_006": round(
                sum(float(r["new_seconds"]) for r in paired.values()), 4
            ),
            "cross_parent_distinct_inputs": [
                x["family"]
                for x in pairs
                if int(x["parents"]) > 1 and int(x["requests"]) == int(x["edits"]) + 1
            ],
            "body_changed_request_same": sum(int(x["same_input"]) for x in pairs),
            "request_changed_answer_same": sum(
                int(x["different_input_same_answer"]) for x in pairs
            ),
            "answer_match_strict_failure_slots": sum(
                x["answer_match"] == "1" and x["strict"] == "0" for x in paired.values()
            ),
            "metrics": changes,
        },
        "additional_calls_007_history": 0,
        "removed": len(removed),
        "changed_winners": 0,
    }


def validate_trace(stages, trace, obs):
    indexed = index(stages, "family", "ordinal")
    require(set(indexed) == {("R125", v) for v in ("7", "1", "2")}, "trace keys")
    index(trace, "family", "ordinal", "rank")
    require({(r["family"], r["ordinal"]) for r in trace} == set(indexed), "extra trace")
    for key, r in indexed.items():
        blocks = sorted(
            (b for b in trace if (b["family"], b["ordinal"]) == key),
            key=lambda x: int(x["rank"]),
        )
        require(
            [int(b["rank"]) for b in blocks] == list(range(1, len(blocks) + 1))
            and len(blocks) == int(r["chunks"]) + 2,
            "rank coverage",
        )
        require(
            len({b["chunk"] for b in blocks}) == len(blocks)
            and sum(int(b["packed_tokens"]) for b in blocks) == 256,
            "trace collision",
        )
        first = blocks[0]
        require(
            first["chunk"] == r["top"]
            and r["source_map"] == "S1=" + r["top"]
            and first["text_class"] == first["packed_class"] == r["top_class"]
            and first["packed_tokens"] == first["tokens"] == "256"
            and first["chars"] == first["packed_chars"] == "348",
            "top mismatch",
        )
        require(
            all(r[f] == obs[key][f] for f in ("source_map", "request", "observation")),
            "trace observation",
        )
        start, end, insert, moved = (
            int(r[k])
            for k in ("removed_start", "removed_end", "insert_end", "moved_chars")
        )
        require(
            end - start == moved
            and r["insert_start"] == "0"
            and insert == moved + 2 * int(bool(moved))
            and int(r["charged"]) == insert + moved
            and int(first["draft_start"]) == insert
            and int(first["draft_end"]) == insert + 348
            and (start >= 348 or not moved),
            "invalid move intervals",
        )
    for k in ("top_class", "packed", "prompt", "decoding", "request", "observation"):
        require(len({x[k] for x in stages}) == 1, "nonidentical packed input")
    require(len({x["ranked_texts"] for x in stages}) == 3, "rank list equality")


def build(items, stages, trace):
    require(read(R2 / "protocol.json")["version"] == V1, "protocol")

    def load(name, field="ordinal"):
        return index(rows(R2 / (name + ".csv")), "family", field)

    offers, guard, paired = map(load, ("offers", "guard", "paired"))
    removed = qualify(offers, guard)
    ledger = index(rows(LEDGER), "id", "arm", "view")
    require(len(ledger) == 2880, "ledger")
    obs = validate_observations(items, offers, paired, ledger)
    validate_trace(stages, trace, obs)
    joint = joined(
        offers,
        guard,
        load("decisions", "arm_id"),
        load("rechecked", "arm_id"),
        load("outcomes", "arm_id"),
        obs,
    )
    pairs = diagnostic(paired, obs, offers, joint)
    summary = summarize(joint, pairs, paired, obs, removed)
    payload = json.dumps(
        [items, stages, trace], sort_keys=True, separators=(",", ":")
    ).encode("utf8")
    require(sha256(payload).digest() == PUBLIC_INPUTS, "anonymous input drift")
    return {
        "observations.csv": items,
        "r125.csv": stages,
        "chunks.csv": trace,
        "joined.csv": joint,
        "pairs.csv": pairs,
        "removed.csv": removed,
        "summary.json": summary,
    }


def check(folder=OUT):
    tables = build(
        *(
            rows(folder / ("history_" + n + ".csv"))
            for n in ("observations", "r125", "chunks")
        )
    )
    for name, data in tables.items():
        f = folder / ("history_" + name)
        require(
            data == (read(f) if name.endswith(".json") else rows(f)),
            "public recount drift " + name,
        )
    print(
        "GEO007 A verified: 640 arm keys, 172 slots, 15 exclusions, 21 paired slots, 18 distinct paired requests."
    )


if __name__ == "__main__":
    check()
