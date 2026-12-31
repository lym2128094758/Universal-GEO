"""Standalone public replay of 010A data. No model, project import or network."""

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research/results/core-research010a"
PRIOR = OUT.parent / "core-research009"


def check(ok, what):
    if not ok:
        raise ValueError(what)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        data = list(reader)
        check(
            len(reader.fieldnames) == len(set(reader.fieldnames))
            and all(None not in r and None not in r.values() for r in data),
            "shape",
        )
        return data


def tally(rows, key):
    return sum(int(r[key]) for r in rows)


def contrast(rows):
    baseline = read(PRIOR / "ledger.csv")
    check(len(rows) == len(baseline) == 20, "incomplete panel")
    paired = {}
    for r, b in zip(rows, baseline, strict=True):
        check(
            all(r[z] == b[z] for z in ("family", "arm", "q", "op", "request")),
            "identity",
        )
        key = (r["arm"], r["op"], r["family"], r["q"])
        check(
            key not in paired and int(r["tokens"]) > 0 and float(r["seconds"]) > 0,
            "budget",
        )
        paired[key] = r
        for z in (
            "strict",
            "match",
            "target_cited",
            "located",
            "share",
            "chars",
            "citations",
            "word",
            "position",
            "clean_chars",
        ):
            check(r["old_" + z] == b[z], "baseline")
        for p in ("old_", "new_"):
            valid, located, target, exact, link, strict = [
                int(r[p + k])
                for k in (
                    "valid",
                    "target_located",
                    "target_cited",
                    "match",
                    "ref_link",
                    "strict",
                )
            ]
            check(
                all(i in (0, 1) for i in (valid, located, target, exact, link, strict)),
                "binary",
            )
            check(
                located <= min(target, valid, int(r[p + "located"]))
                and valid <= int(r[p + "citations"])
                and valid + int(r[p + "source_empty"]) <= 1,
                "evidence",
            )
            ids = [] if r[p + "ids"] == "NONE" else r[p + "ids"].split("|")
            allowed = {str(i + 1) for i in range(int(b["sources"]))}
            check(
                valid
                == int(bool(ids) and set(ids) <= allowed and r[p + "residue"] == "0"),
                "format",
            )
            check(
                target == int(bool(set(ids).intersection(b["target"].split("|"))))
                and len(ids) == int(r[p + "citations"]),
                "binding",
            )
            check(strict == exact * link * located, "strict")
            check(
                float(r[p + "chars"])
                == float(r[p + "word"]) * int(r[p + "clean_chars"]),
                "attribution",
            )
    stats = {}
    for arm in "AB":
        for op in "OHE":
            group = [r for r in rows if (r["arm"], r["op"]) == (arm, op)]
            stats[arm + op] = [
                len(group),
                *(
                    tally(group, "new_" + k)
                    for k in (
                        "valid",
                        "match",
                        "target_cited",
                        "target_located",
                        "strict",
                    )
                ),
                sum(float(r["new_chars"]) for r in group),
            ]
            if op == "O":
                continue
            for p in ("old_", "new_"):
                diff = {}
                for k in {r["family"] for r in group}:
                    diff[k] = mean(
                        int(paired[arm, op, k, q][p + "strict"])
                        - int(paired[arm, "O", k, q][p + "strict"])
                        for q in "12"
                    )
                stats[arm + op + p + "pp"] = 100 * mean(diff.values())
    stats["valid_pp"] = 5 * (tally(rows, "new_valid") - tally(rows, "old_valid"))
    stats["strict_pp"] = 5 * (tally(rows, "new_strict") - tally(rows, "old_strict"))
    return stats


def verify(folder=OUT):
    lock = json.loads((folder / "lock.json").read_text(encoding="utf8"))
    check(lock["cap"] == 20 and len(lock["files"]) == 4, "cap")
    for name, digest in lock["files"].items():
        check(
            list(
                hashlib.sha256(
                    (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
                ).digest()
            )
            == digest,
            "freeze " + name,
        )
    rows = read(folder / "contrast.csv")
    print(contrast(rows))
    print(
        "attempts",
        len(rows),
        "tokens",
        tally(rows, "tokens"),
        "changed",
        tally(rows, "changed"),
    )
    panel = json.loads((PRIOR / "lock.json").read_text(encoding="utf8"))["order"]
    offers = {(r["family"], r["op"]): r["eligible"] for r in read(PRIOR / "offers.csv")}
    first = read(folder / "screen.csv")
    second = read(folder / "balanced.csv")
    check(len(first) == len(second) == len(panel) == 160, "scope")
    for group in (first, second):
        for r, z in zip(group, panel, strict=True):
            check(all(r[k] == str(v) for k, v in z.items()), "cohort")
            check(
                r["first"] == r["all"].split("|")[0]
                and int(r["eligible"]) == (r["all"] == "PASS"),
                "decision",
            )
            check(all(r[t] == offers[r["family"], t] for t in "HE"), "parent")
            if r["generated"] == "1":
                check(
                    r["inverse"] == "1"
                    and int(r["edit_dependent"])
                    == ("DEPENDENCY" in r["all"].split("|")),
                    "gate",
                )
            else:
                check(
                    r["inverse"] == r["edit_dependent"] == "UNKNOWN"
                    and r["eligible"] == "0",
                    "unknown",
                )
        print(
            tally(group, "generated"),
            tally(group, "eligible"),
            Counter(r["first"] for r in group),
        )
    check(
        all(
            a == b or a["first"] == "ENCLOSURE"
            for a, b in zip(first, second, strict=True)
        ),
        "other rule changes",
    )
    keys = {
        (r["family"], q, a)
        for r in second
        if r["eligible"] == "1" and r["phase"] != "screen"
        for q in "12"
        for a in "AB"
    }
    exposed = read(folder / "balanced_exposure.csv")
    check(
        len(exposed) == len(keys)
        and {(r["family"], r["q"], r["arm"]) for r in exposed} == keys,
        "exposure",
    )
    check(
        all(
            int(r["boundary"]) <= min(int(r[k]) for k in ("left", "right", "target"))
            for r in exposed
        ),
        "boundary",
    )
    trace = read(folder / "balanced_trace.csv")
    by = {(r["family"], r["q"], r["op"], r["side"]): r for r in trace}
    check(len(by) == len(trace) == len(keys) * 2, "flank keys")
    for r in exposed:
        if r["arm"] != "B":
            continue
        for side in ("left", "right"):
            for op, prefix in (("O", "old_"), ("S", "")):
                block = by[r["family"], r["q"], op, side]
                check(
                    block["visible"] == r[prefix + side]
                    and 0
                    <= int(block["packed_tokens"])
                    <= int(block["block_tokens"])
                    <= 256,
                    "flank binding",
                )
                check(
                    int(block["used"]) <= 256 and int(block["final_count"]) <= 5,
                    "pack budget",
                )
    print(
        "visibility",
        Counter((r["arm"], r["old_left"], r["left"], r["boundary"]) for r in exposed),
    )


if __name__ == "__main__":
    verify()
