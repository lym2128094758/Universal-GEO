"""Historical V3 replay. Profile the real insertions, including duplicates."""

import sys
from collections import Counter
from pathlib import Path

from geo.studio.engine_v1 import OBJECTIVES, compile_plan
from geo.studio.engine_v3_lab import diagnose, experiment, locations
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash


def replay(d):
    t = d["text"]
    qs = d["questions"]
    p = compile_plan(
        {"text": t, "format": "markdown", "frozen": []},
        {
            "queries": qs,
            "revision": 1,
            "stamp": "evaluation",
            "scope": "",
            "name": d["id"],
            "paused": False,
        },
        [],
        OBJECTIVES[0],
        False,
    )
    raw = []

    def watch(frame, event, arg):
        if (
            event == "call"
            and frame.f_code.co_qualname == experiment.__qualname__ + ".<locals>.insert"
        ):
            raw.append(frame.f_locals["row"])

    prior = sys.getprofile()
    try:
        sys.setprofile(watch)
        z = experiment(p, [], "auto")
    finally:
        sys.setprofile(prior)
    assert len(raw) == z["raw"]
    return dict(
        design=d,
        diagnosis=diagnose(p),
        locations=locations(t, qs),
        blocks=sum(bool(x.strip()) for x in t.splitlines()),
        raw_rows=raw,
        **z,
    )


def flags(r):
    g = r["gate"]
    n = sum(x < 0 for x in r["changes"])
    safe = g["eligible"]
    assert r["eligible"] == (safe and not n)
    return {
        "wp": g["wp13"] == "PASS",
        "proof": g["shadow"] == "PROVED",
        "joint": safe,
        "one_drop": safe and n == 1,
        "only_drop": safe and n == 1 and r["gain"] > 0,
        "any_drop": safe and n > 0,
        "target_drop": safe and min(r["changes"][:2]) < 0,
        "probe_drop": safe and (r["non_target"] or 0) < 0,
        "rank": r["eligible"],
        "zero": r["eligible"] and r["gain"] == 0,
        "positive": r["eligible"] and r["gain"] > 0,
    }


def main(root, dest):
    lock = read(root / "V3-protocol.json")
    assert all(file_hash(root / "sealed" / k) == h for k, h in lock["inputs"].items())
    docs = read(root / "sealed/design.json")
    families = []
    details = []
    groups = {}
    for d in docs:
        k = d["id"]
        f = root / "choices3" / (k + ".json")
        assert file_hash(f) == lock["choices"][k]
        saved = read(f)
        z = replay(d)
        assert (
            z["chosen"] == saved["texts"]["V3"]
            and saved["diag"]["generated"] == z["raw"]
        )
        assert saved["diag"]["diagnostics"] == [
            {
                "op": r["op"],
                "gain": r["gain"],
                "wp13": r["gate"]["wp13"],
                "proof": r["gate"]["shadow"],
            }
            for r in z["rows"]
        ]
        store(dest / "records" / f.name, z)
        c = Counter()
        for j, r in enumerate(z["rows"]):
            g = r["gate"]
            status = flags(r)
            c.update(status)
            a = groups.setdefault(r["op"], Counter())
            a.update(status)
            a["n"] += 1
            details.append(
                dict(
                    family=k,
                    idx=j,
                    operation=r["op"],
                    legacy=g["wp13"],
                    shadow=g["shadow"],
                    reasons="|".join(g["reasons"]),
                    findings="|".join(g["findings"]),
                    gain=r["gain"],
                    probe=r["non_target"],
                    cost=r["cost"],
                    **{n: int(v) for n, v in status.items()},
                )
            )
        reason = (
            "edit"
            if c["positive"]
            else "flat"
            if c["rank"]
            else "drop"
            if c["joint"]
            else "joint_rejected"
            if z["rows"]
            else "no_distinct"
            if z["raw"]
            else "no_slot"
        )
        families.append(
            dict(
                family=k,
                blocks=z["blocks"],
                locations=len(z["locations"]),
                raw=z["raw"],
                unique=len(z["rows"]),
                reason=reason,
                candidate_cost=sum(r["cost"] for r in z["rows"]),
                **{name: c[name] for name in list(details[0])[10:]},
            )
        )
        print(k, reason, flush=True)
    assert len(families) == 180 and sum(r["reason"] == "edit" for r in families) == 5
    write(dest / "families.csv", families)
    write(dest / "candidates.csv", details)
    write(dest / "strategies.csv", [dict(op=k, **v) for k, v in groups.items()])
    print(Counter(r["reason"] for r in families))
    print(
        {
            key: (sum(r[key] for r in families), sum(r[key] > 0 for r in families))
            for key in list(families[0])[3:]
            if key != "reason"
        }
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
