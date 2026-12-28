"""Unlock only after all primary and reverse labels are frozen. No article export."""

import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

from scripts.bt_history import write
from scripts.v4_machine_review import digest, put, read, schedule


def kappa(x, y):
    n = len(x)
    if n != len(y) or not n:
        raise ValueError("paired labels")
    agreement = sum(a == b for a, b in zip(x, y, strict=True)) / n
    cx, cy = Counter(x), Counter(y)
    chance = sum(v * cy[k] for k, v in cx.items()) / n**2
    return agreement, (agreement - chance) / (1 - chance) if chance < 1 else None


def alpha(panel):
    """Nominal Krippendorff alpha. Balanced, complete ratings."""
    if not panel or len(panel[0]) < 2 or len({len(p) for p in panel}) != 1:
        raise ValueError("unbalanced")
    counts = Counter(t for row in panel for t in row)
    total = sum(counts.values())
    expected = 1 - sum(n * (n - 1) for n in counts.values()) / (total * (total - 1))
    pairs = [a != b for row in panel for a, b in combinations(row, 2)]
    return 1 - sum(pairs) / len(pairs) / expected if expected else None


def category(base, panel):
    pool = {}
    for p in base.glob("GEO-ENGINE-V2/10_*/pool1/V*.json"):
        data = read(p)
        for k, v in data["options"].items():
            if k != "A0":
                pool[digest([data["options"]["A0"]["text"], v["text"]])] = (
                    v["operation"],
                    k,
                )
    groups = []
    for i, x in enumerate(panel):
        src = x["source"]
        candidate = x["b"] if x["a"] == src else x["a"]
        if i < 7:
            op = ["summary", "lead", "lead", "OP_03B", "ordinary", "OP_03B", "OP_03B"][
                i
            ]
            arm = ["summary", "lead", "lead", "A3", "rawA2", "A3", "A3"][i]
        else:
            op, arm = pool.get(digest([src, candidate]), ("unmatched", "unmatched"))
        groups.append((op, arm))
    return groups


def analyze(base, out, public):
    panel, jobs = schedule(base, out)
    machines = [read(out / "machine" / (j["job"] + ".json")) for j in jobs]
    assert len(machines) == 121 and len({r["job"]["job"] for r in machines}) == 121
    for j, r in zip(jobs, machines, strict=True):
        x = panel[j["i"]]
        t = x["source"]
        v = x["b"] if x["a"] == t else x["a"]
        assert j == r["job"] and digest([t, v, x["questions"]]) == r["binding"]
        assert (
            len(r["dimensions"]) == 18
            and not r["authorized_for_save"]
            and not r["approval"]
            and r["machine_only"]
        )
        assert all(y["status"] != "NOT_RUN" for y in r["roles"].values())
    put(out / "ratings-lock.json", {r["job"]["job"]: digest(r) for r in machines})
    cats = category(base, panel)
    put(
        out / "unblind-local.json",
        [
            {
                "id": x["id"],
                "op": c[0],
                "arm": c[1],
                "candidate_side": "左" if j["flip"] else "右",
            }
            for x, j, c in zip(panel, jobs[:109], cats, strict=True)
        ],
    )
    counts = []
    for j, r in zip(jobs, machines, strict=True):
        x = panel[j["i"]]
        v = x["b"] if x["a"] == x["source"] else x["a"]
        t = x["source"]
        row = {
            "id": j["job"],
            "i": j["i"] + 1,
            "repeat": int(j["reverse"]),
            "left_candidate": int(j["flip"]),
            "op": cats[j["i"]][0],
            "arm": cats[j["i"]][1],
            "longer": int(len(v) > len(t)),
            "same_length": int(len(v) == len(t)),
        }
        for k, a in r["roles"].items():
            row[k] = a["status"]
            if k in "AC":
                row[k + "_pick"] = {
                    "左": "left",
                    "右": "right",
                    "相当": "tie",
                    "不明": "unknown",
                }[a["pick"]]
                row[k + "_excerpt"] = int(a["excerpt"])
                row[k + "_vote"] = (
                    ("edit" if a["pick"] == ("左" if j["flip"] else "右") else "source")
                    if a["pick"] in ("左", "右")
                    else row[k + "_pick"]
                )
        counts.append(row)
    first, rev = counts[:109], counts[109:]
    public.mkdir(exist_ok=True, parents=True)
    write(public / "review-votes.csv", counts)
    sk = {}
    for k in "AC":
        longer = [
            r
            for r in first
            if not r["same_length"] and r[k + "_vote"] in ("edit", "source")
        ]
        sk[k] = {
            "pick": dict(Counter(r[k + "_pick"] for r in first)),
            "candidate": sum(r[k + "_vote"] == "edit" for r in first),
            "excerpt": sum(r[k + "_excerpt"] for r in first),
            "longer_n": len(longer),
            "longer_pick": sum(
                (r[k + "_vote"] == "edit") == bool(r["longer"]) for r in longer
            ),
            "reversal_same": sum(
                first[r["i"] - 1][k + "_vote"] == r[k + "_vote"] for r in rev
            ),
        }
    matched = [r for r in first if r["arm"] == "rawA2"]
    scores = []
    for left, right in combinations("ABCD", 2):
        rate, k = kappa([r[left] for r in first], [r[right] for r in first])
        scores.append({"pair": left + right, "agreement": rate, "kappa": k})
    controls = read(out / "controls-local.json")
    controlrows = []
    details = []
    for x in controls:
        z = read(out / "controls" / (str(x["row"]) + ".json"))
        assert z["binding"] == digest([x["source"], x["candidate"], []])
        details.append(z)
        controlrows.append(
            {
                "id": x["row"],
                "truth": x["truth"],
                "op": x["op"],
                **{k: v["status"] for k, v in z["roles"].items()},
            }
        )
    assert len(controlrows) == 60
    write(public / "review-controls.csv", controlrows)
    skill = {}
    for truth in ["safe", "danger", "uncertain"]:
        arr = [r for r in controlrows if r["truth"] == truth]
        assert len(arr) == 20
        skill[truth] = {k: dict(Counter(r[k] for r in arr)) for k in "ABCDE"}
        skill[truth]["A_B_both_pass"] = sum(r["A"] == r["B"] == "PASS" for r in arr)
        skill[truth]["A_B_both_nonpass"] = sum(
            r["A"] != "PASS" and r["B"] != "PASS" for r in arr
        )
    outcomes = []
    for op in sorted({r["op"] for r in first}):
        arr = [r for r in first if r["op"] == op]
        outcomes.append(
            dict(
                op=op,
                n=len(arr),
                **{k + "_pass": sum(r[k] == "PASS" for r in arr) for k in "ABCDE"},
                review=sum(r["E"] == "REVIEW_REQUIRED" for r in arr),
                block=sum(r["E"] == "HARD_BLOCK" for r in arr),
            )
        )
    write(public / "review-operations.csv", outcomes)
    cost = {}
    for name, group in [("cache", machines), ("control-cache", details)]:
        requests = [k for r in group for k in r["requests"]]
        records = [read(out / name / (k + ".json")) for k in sorted(set(requests))]
        assert all(
            digest(
                [
                    machines[0]["version"],
                    a["backend"]["version"],
                    a["role"],
                    a["prompt"],
                    137,
                    0,
                    80,
                ]
            )
            == a["key"]
            for a in records
        )
        cost[name] = {
            "slots": len(requests),
            "unique": len(records),
            "reuse": len(requests) - len(records),
            "prompt_tokens": sum(a["usage"]["prompt_tokens"] for a in records),
            "completion_tokens": sum(a["usage"]["completion_tokens"] for a in records),
            "elapsed": sum(a["elapsed"] for a in records),
            "devices": dict(Counter(a["backend"]["device_requested"] for a in records)),
            "nli": {
                k: sum(r["nli_cost"].get(k, 0) for r in group)
                for k in ("tokens", "pairs", "seconds")
            },
        }
    report = {
        "primary": 109,
        "reverse": 12,
        "held_by_operation": outcomes,
        "roles": {k: dict(Counter(r[k] for r in first)) for k in "ABCDE"},
        "no_production_approval": True,
        "human": 0,
        "family_A_C": "Qwen2.5 1.5B",
        "family_B": "mDeBERTa",
        "D": "program",
        "E": "rule arbitration",
        "matching_generator_family_n": len(matched),
        "matching_generator_family_picks": {
            k: sum(r[k + "_vote"] == "edit" for r in matched) for k in "AC"
        },
        "bias": sk,
        "agreement": scores,
        "alpha_ABCD": alpha([[r[k] for k in "ABCD"] for r in first]),
        "alpha_ABD": alpha([[r[k] for k in "ABD"] for r in first]),
        "reversed_E_same": sum(first[r["i"] - 1]["E"] == r["E"] for r in rev),
        "controls": skill,
        "cost": cost,
    }
    put(public / "review-statistics.json", report)
    print(report)


if __name__ == "__main__":
    analyze(*map(Path, sys.argv[1:]))
