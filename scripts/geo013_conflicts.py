"""Rebuild rejected slots. Save text for blinded review only outside the repository."""

import random
from collections import Counter

from scripts.geo013_check import audit, inverse_old
from scripts.geo013_run import (
    OUT,
    PRE,
    STYLES,
    WORK,
    check,
    old,
    ops,
    panel,
    read,
    reconstruct,
    safe,
)
from scripts.geo013_verify import emit


def main():
    safe()
    data = panel()
    rows = []
    material = {}
    for r in read(PRE / "offers.csv"):
        if r["version"] not in STYLES or r["shadow"] != "PASS" or r["gate"] != "0":
            continue
        k = r["family"]
        s = data[k]["text"]
        p, t, _ = reconstruct(s, r)
        check(ops.verify(s, t, p) == "PASS", "status")
        check(material.setdefault(r["body"], (s, t)) == (s, t), "alias")
        rev = inverse_old(s, t, r)
        x = audit(s, t, p.lo, p.hi, p.op, rev)
        flags = r["reasons"].split("|")
        check(
            ("DEPENDENCY" in flags) == bool(x["persisted"] + x["new"])
            and ("RISK_DELTA" in flags) == bool(x["risk_delta"]),
            "risk drift",
        )
        rows.append(
            {
                **{
                    n: r[n]
                    for n in (
                        "family",
                        "body",
                        "version",
                        "op",
                        "parent",
                        "start",
                        "end",
                        "reasons",
                    )
                },
                **x,
            }
        )
    check(
        len(rows) == 906 and len(set(material.values())) == len(material), "conflicts"
    )
    emit(OUT / "conflicts.csv", rows, True)
    rng = random.Random(13090)
    order = list(material)
    rng.shuffle(order)
    cards = []
    key = []
    for i, b in enumerate(order, 1):
        swap = rng.randrange(2)
        s, t = material[b]
        cards.append(
            {
                "id": i,
                "left": t if swap else s,
                "right": s if swap else t,
                "subject": None,
                "scope": None,
                "temporal": None,
                "support": None,
                "verdict": None,
            }
        )
        key.append({"id": i, "body": b, "left_edited": swap})
    old.seal(WORK / "blind-cards.json", cards)
    old.seal(WORK / "private-key.json", key)
    print(
        len(rows),
        len(cards),
        Counter(r["closure"] for r in rows),
        Counter(r["inverse"] for r in rows),
    )


if __name__ == "__main__":
    main()
