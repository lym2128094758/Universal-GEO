"""Compute family-paired contrasts on frozen, scored local receipts."""

import argparse
import functools
import operator
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from scripts.rd2_audit225 import read, store
from scripts.rd4_audit402 import holm
from scripts.rd4_matrix421 import metrics


def compare(rows):
    m = [r for r in rows if r["engine_id"] == "GE-02"]
    index = {(r["family"], r["qid"], r["arm"]): r for r in m}
    if len(index) != len(m):
        raise ValueError("Duplicate assignment")
    out = []
    for a, b in [("A" + str(i), "A0") for i in range(1, 7)] + [
        ("A5", "A2"),
        ("A6", "A3"),
    ]:
        for endpoint in ("official", "sentence_proxy", "all"):
            for field in ("correct", "adopted", "hit", "joint", "exact", "supported"):
                for q in (None, 1):
                    values = defaultdict(list)
                    for r in m:
                        if (
                            r["arm"] != a
                            or (q is not None and r["qid"] != q)
                            or endpoint not in ("all", r["endpoint"])
                        ):
                            continue
                        other = index[r["family"], r["qid"], b]
                        if r[field] is not None and other[field] is not None:
                            values[r["family"]].append(
                                int(r[field]) - int(other[field])
                            )
                    if not values:
                        continue
                    paired = metrics([mean(x) for x in values.values()])
                    out.append(
                        dict(
                            contrast=a + "-" + b,
                            endpoint=endpoint,
                            metric=field,
                            qid=q,
                            **paired,
                            tie=len(values) - paired["win"] - paired["loss"],
                        )
                    )
    primary = [
        x
        for x in out
        if x["contrast"] == "A5-A0"
        and x["endpoint"] == "official"
        and x["metric"] in ("correct", "adopted")
        and x["qid"] is None
    ]
    holm(primary)
    return out


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[
            tuple(r[k] for k in ("engine_id", "generator", "arm", "endpoint", "seed"))
        ].append(r)
    res = []
    for (e, g, a, t, s), v in groups.items():
        res.append(
            dict(
                engine=e,
                generator=g,
                arm=a,
                endpoint=t,
                seed=s,
                rows=len(v),
                families=len({r["family"] for r in v}),
                requests=len({r["request"] for r in v}),
                **{
                    k: sum(bool(r[k]) for r in v)
                    for k in [
                        "parsed",
                        "changed",
                        "abstain",
                        "hit",
                        "context",
                        "joint",
                        "title_hit",
                        "conditional",
                        "correct",
                        "named",
                        "exact",
                        "supported",
                        "fact",
                        "adopted",
                        "unique_in_pack",
                        "claim_unverified",
                        "attribution_error",
                    ]
                },
                conditional_n=sum(r["conditional"] is not None for r in v),
                fallback=sum(r["status"] == "FALLBACK" for r in v),
                blocked=sum(r["status"] == "BLOCKED" for r in v),
            )
        )
    return res


def evaluate(root):
    data = {k: read(root / k / "scored-local.json") for k in ("smoke", "full", "paper")}
    total = functools.reduce(operator.iadd, data.values(), [])
    return {
        "observations": len(total),
        "requests": len({r["request"] for r in total}),
        "families": len({r["family"] for r in total}),
        "questions": len({(r["family"], r["qid"]) for r in total}),
        "counts": {k: summarize(v) for k, v in data.items()},
        "paired": compare(data["full"]),
        "selection": Counter(
            r["status"]
            for r in data["full"]
            if r["arm"] == "A5" and r["engine_id"] == "GE-02" and r["qid"] == 0
        ),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    args = p.parse_args()
    store(args.root / "summary.json", evaluate(args.root))
