"""Recount published rows; optional identity audit stays local."""

import csv
import json
import re
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from statistics import mean

from scripts.engine_v3_stats import paired

ROOT = Path("research/review")


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def table(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(p, rows):
    p.parent.mkdir(exist_ok=True, parents=True)
    with p.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def recount(dest):
    out = []
    for stage, src in zip(
        ["MVP", "V1", "V2", "V3", "V3-second"],
        [
            "mvp001/08_experiment_results.csv",
            "engine03/observations.csv",
            "engine-v2-c/scores.csv",
            "engine-v3-c/scores.csv",
            "engine-v3-c/scores.csv",
        ],
        strict=True,
    ):
        data = table(ROOT / src)
        for arm in ("A0", "A3", "A7", "V3"):
            if (
                arm == "A7"
                and stage in ("MVP", "V1")
                or arm == "V3"
                and not stage.startswith("V3")
            ):
                continue
            z = [
                r
                for r in data
                if r.get("method", r.get("arm")) == arm
                and r.get("phase", "full") == "full"
                and r.get("endpoint", "official") == "official"
                and r.get("batch", "primary") == "primary"
                and r.get("engine", "GE-02") == "GE-02"
                and r.get("model", "qwen25_15b") == "qwen25_15b"
                and r.get("role", "0")
                == (
                    "hidden0" if stage == "V1" else "1" if stage == "V3-second" else "0"
                )
            ]
            assert len(z) == len({r.get("query_id", r.get("family")) for r in z})
            if stage == "V1" and arm == "A3":
                eligible = {
                    r["family"]
                    for r in table(ROOT / "engine03/candidates.csv")
                    if r["arm"] == "A3" and r["eligible"] == "1"
                }
                base = {
                    r["family"]: r
                    for r in data
                    if r["batch"] == "primary"
                    and r["role"] == "hidden0"
                    and r["arm"] == "A0"
                }
                write(
                    dest / "fallback.csv",
                    [
                        {
                            "family": r["family"],
                            "raw": r["correct"],
                            "policy": base[r["family"]]["correct"],
                            "raw_parsed": r["parsed"],
                            "policy_parsed": base[r["family"]]["parsed"],
                        }
                        for r in z
                        if r["family"] not in eligible
                    ],
                )
                z = [r if r["family"] in eligible else base[r["family"]] for r in z]
            out.append(
                {
                    "stage": stage,
                    "arm": arm,
                    "n": len(z),
                    "correct": sum(
                        int(r.get("answer_correct", r.get("correct"))) for r in z
                    ),
                    "adopted": sum(
                        int(r.get("strict_citation", r.get("adopted"))) for r in z
                    ),
                    "parsed": sum(int(r["parsed"]) for r in z),
                }
            )
    write(dest / "counts.csv", out)
    data = table(ROOT / "engine-v3-c/scores.csv")
    idx = {
        (r["family"], r["role"], r["arm"]): r
        for r in data
        if r["model"] == "qwen25_15b"
    }
    rows = []
    for metric in ["correct", "adopted", "hit"]:
        for role in ("0", "1", "family-mean"):
            for subset in ["all", "parsed", *sorted({r["topic"] for r in data})]:
                by = defaultdict(list)
                for (k, j, a), x in idx.items():
                    if (
                        a != "A0"
                        or role not in [j, "family-mean"]
                        or subset not in ("all", "parsed", x["topic"])
                    ):
                        continue
                    y = idx[k, j, "A3"]
                    if subset == "parsed" and "0" in [x["parsed"], y["parsed"]]:
                        continue
                    by[k].append((int(x[metric]), int(y[metric])))
                u, v = zip(
                    *[
                        (mean(i for i, j in vals), mean(j for i, j in vals))
                        for vals in by.values()
                    ],
                    strict=True,
                )
                diffs = [b - a for a, b in zip(u, v, strict=True)]
                stat = paired(diffs)
                rows.append(
                    dict(
                        role=role,
                        subset=subset,
                        metric=metric,
                        baseline=mean(u),
                        fixed=mean(v),
                        relative=mean(diffs) / mean(u) if sum(u) else None,
                        **stat,
                    )
                )
    write(dest / "exploratory.csv", rows)
    return out, rows


def overlap(base, dest):
    sets = {}
    norm = lambda t: re.sub(r"\W", "", t.casefold())
    docs = [
        d
        for d in read(base / "GEO-MVP-001/inputs/batch.json")
        if d["group"] in ("DRCD", "CMRC")
    ]
    sets["MVP"] = [
        {norm(d["title"]) for d in docs},
        {norm(d["text"]) for d in docs},
        {norm(q) for d in docs for q in d["queries"][:2]},
    ]
    for i, pat in enumerate(["03", "10", "18"], 1):
        r = next(base.glob(f"GEO-ENGINE-V{i}/{pat}_*/sealed"))
        docs = read(r / "design.json")
        if i == 2:
            split = read(r.parent / "protocol-v2-r1.json")["split"]
            docs = [d for d in docs if split[d["id"]] == "test"]
        keys = read(r / "keys-local.json")
        labs = read(r / "hidden-local.json")
        sets[f"V{i}"] = [
            {norm(keys[d["id"]]["title"]) for d in docs},
            {norm(d["text"]) for d in docs},
            {
                norm(q)
                for d in docs
                for q in d["questions"] + [x["query"] for x in labs[d["id"]]["hidden"]]
            },
        ]
    write(
        dest / "overlap.csv",
        [
            dict(
                left=a,
                right=b,
                **{
                    name: len(sets[a][i] & sets[b][i])
                    for i, name in enumerate(["title", "text", "query"])
                },
            )
            for a, b in combinations(sets, 2)
        ],
    )


if __name__ == "__main__":
    dst = Path(sys.argv[1])
    counts, rows = recount(dst)
    if len(sys.argv) > 2:
        overlap(Path(sys.argv[2]), dst)
    print(counts, [r for r in rows if r["subset"] == "all" and r["role"] == "0"])
