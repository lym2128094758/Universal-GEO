"""Private recheck, without inference. No protected text is exported."""

import csv
from collections import Counter

from scripts import geo013_check as guard
from scripts.geo013_expand import propose
from scripts.geo013_run import (
    OUT,
    WORK,
    cached,
    check,
    frozen,
    initial,
    matrix,
    old,
    panel,
    read,
)
from scripts.geo013_verify import emit


def stress(data):
    actual = {
        (r["family"], r["version"], r["op"], int(r["start"]), int(r["end"])): r
        for r in read(OUT / "expansion.csv")
    }
    seen = set()
    rows = []
    for k, d in data.items():
        s = d["text"]
        g = guard.enrich(s)
        for v in "HJKM":
            for op, lo, hi, t, _ in propose(s, g, v):
                n = g[lo]
                r = actual.get((k, v, op, n.a, g[hi].b))
                if not r or r["shadow"] != "PASS" or (k, t) in seen:
                    continue
                seen.add((k, t))
                check(guard.judge(s, t, lo, hi, op, v) == "PASS", "record")
                changes = {
                    "OWNER": t.replace(n.owner, "另一处所", 1),
                    "APPEND": t + "附加断言。",
                    "DELETE": t.replace(n.text[-2:], "", 1),
                }
                for tag, terms in zip(
                    ("DATE", "NEGATION", "CONDITION", "LIMIT", "NUMBER"),
                    n.tags,
                    strict=True,
                ):
                    if terms:
                        changes[tag] = t.replace(terms[0], "另值", 1)
                for kind, modified in changes.items():
                    if modified == t:
                        continue
                    result = guard.judge(s, modified, lo, hi, op, v)
                    rows.append(
                        {
                            "family": k,
                            "body": r["body"],
                            "type": kind,
                            "observed": result,
                            "detected": int(result != "PASS"),
                        }
                    )
    emit(OUT / "mutations.csv", rows, True)
    print("mutation", len(seen), len(rows), Counter(r["detected"] for r in rows))


def main():
    data = panel()
    jobs = frozen("first")
    replay = matrix(data, initial(data))
    check(
        len(jobs) == len(replay)
        and all(
            all(j[n] == v for n, v in r.items())
            for r, j in zip(replay, jobs, strict=True)
        ),
        "first rebuild",
    )
    all_jobs = jobs + frozen("second")
    receipts = {}
    misses = []
    for j in all_jobs:
        key = j["key"]
        calc = old.fingerprint(j["spec"])
        check(
            key == calc and old.fingerprint(j["prompt"]) == j["spec"]["input"],
            "request identity",
        )
        r = cached(j)
        check(receipts.setdefault(key, r) == r, "duplicate identity")
        if r["status"] != "complete":
            check(
                r["finish"] == "length" and r["usage"]["completion_tokens"] == 320,
                "missing reason",
            )
            misses.append(j["request"])
    attempts = {p.stem for p in (WORK / "answers").glob("*.attempt")}
    check(
        attempts == {j["key"] for j in all_jobs if j["origin"] == "013"}
        and len(attempts) <= 600,
        "attempts",
    )
    rows = []
    for name, log in (("first", "resources.csv"), ("second", "resources2.csv")):
        receipt = old.read(WORK / (name + "-done.json"))
        with (WORK / log).open(encoding="utf-8-sig") as f:
            samples = [list(map(int, x)) for x in csv.reader(f)]
        rows.append(
            {
                "batch": name,
                "cumulative_attempts": receipt["seen"],
                "cumulative_complete": receipt["complete"],
                "seconds": receipt["seconds"],
                "samples": len(samples),
                "peak_used_mib": max(x[1] for x in samples),
                "min_free_mib": min(x[2] for x in samples),
                "peak_c": max(x[3] for x in samples),
                "project_free_bytes": min(x[4] for x in samples),
                "work_free_bytes": min(x[5] for x in samples),
            }
        )
    emit(OUT / "resources.csv", rows, True)
    print("sealed", len(all_jobs), len(receipts), len(attempts), "length", misses)
    stress(data)


if __name__ == "__main__":
    main()
