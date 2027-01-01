"""Local only. Freeze all arms before generation. No score or reference input."""

import argparse
import hashlib
import os
import time
from collections import Counter
from pathlib import Path

from scripts import geo012_graph as graph
from scripts import geo012_ops as ops
from scripts.geo010_collect import BASE, marked, old
from scripts.geo010_collect import WORK as A10
from scripts.geo010b_run import WORK as B10
from scripts.geo010b_run import panel
from scripts.geo011_train import read
from scripts.geo011_train import require as check

PRE = old.OUT.parent / "core-research012"
OUT = PRE.parent / "core-research013"
WORK = BASE.parent / "geo013"
HISTORY = {"009": BASE, "010A": A10, "010B": B10}
CAP = 600
STYLES = {"L": "block", "E": "block", "R": "inline", "F": "focus", "G": "compact"}
NA = "UNKNOWN"


def reconstruct(s, r):
    v = r["version"]
    g = graph.graph(s)
    p = ops.Plan(r["op"], int(r["seed"]), int(r["lo"]), int(r["hi"]), STYLES[v])
    t, m = ops.render(s, g, p)
    check(
        g[p.lo].a == int(r["start"])
        and g[p.hi].b == int(r["end"])
        and len(t) - len(s) == int(r["cost"]),
        "span",
    )
    return p, t, m


def initial(data):
    sample = {}
    for r in read(PRE / "offers.csv"):
        if r["version"] not in STYLES or (r["gate"], r["quality"], r["shadow"]) != (
            "1",
            "PASS",
            "PASS",
        ):
            continue
        k = r["family"]
        s = data[k]["text"]
        p, t, m = reconstruct(s, r)
        check(
            ops.verify(s, t, p) == "PASS"
            and ops.inverse(s, t, p, graph.graph(s))
            and m not in s
            and t.count(m) == 1,
            "qualification",
        )
        group = sample.setdefault(k, {})
        item = group.setdefault(
            t,
            {
                "body": r["body"],
                "structure": r["structure"],
                "parent": r["parent"],
                "start": int(r["start"]),
                "end": int(r["end"]),
                "marker": m,
                "mapping": [],
            },
        )
        check(item["body"] == r["body"] and item["parent"] == r["parent"], "body map")
        item["mapping"].append(r["version"] + "-" + r["op"])
    check(
        {k: len(d) for k, d in sample.items()} == {"R090": 14, "R035": 3, "R144": 3},
        "cohort",
    )
    return sample


def public(j):
    return {
        k: v
        for k, v in j.items()
        if k not in {"key", "parts", "owners", "target", "spec", "prompt"}
    }


def matrix(data, sample, first=True):
    units = old.tokenizer_units()
    docs = {k: d["text"] for k, d in data.items()}
    check(len(set(docs.values())) == 160, "panel")
    replay = {
        (r["body"], r["q"]): r
        for r in read(PRE / "replay.csv")
        if r["version"] in STYLES
    }
    controls = {
        (r["family"], r["q"]): r["request"] for r in read(B10_FILE) if r["arm"] == "B"
    }
    jobs = []
    for z in old.design()[:120]:
        k = z["family"]
        if k not in sample:
            continue
        s = docs[k]
        check(len(data[k]["questions"]) == 2, "panel questions")
        for arm in "AB":
            for i, q in enumerate(data[k]["questions"], 1):
                base = old.make_parts(q, docs, k, s, z["position"], arm, units)
                check(
                    base and (arm != "A" or len(set(base["owners"])) == 5),
                    "missing source",
                )
                for t, item in [(s, None), *sample[k].items()]:
                    a = (
                        old.make_parts(q, docs, k, t, z["position"], arm, units)
                        if item
                        else base
                    )
                    check(
                        a
                        and (
                            arm != "B" or 0 < a["used"] <= 256 and len(a["parts"]) <= 5
                        ),
                        "budget",
                    )

                    def other(u, k=k):
                        return [
                            (n, x, u["parts"][str(n)])
                            for n, x in enumerate(u["owners"], 1)
                            if x != k
                        ]

                    comp = int(other(a) != other(base))
                    owners = int(
                        [x for x in a["owners"] if x != k]
                        != [x for x in base["owners"] if x != k]
                    )
                    if arm == "A":
                        check(
                            not comp
                            and a["owners"] == base["owners"]
                            and a["target"] == [str(z["position"])]
                            and all(units.count(x) <= 256 for x in a["parts"].values()),
                            "fixed",
                        )
                    visible = [a["parts"][n] for n in a["target"]]
                    orig = [base["parts"][n] for n in base["target"]]
                    prompt, spec = marked(q, a["parts"])
                    key = old.fingerprint(spec)
                    if not item and arm == "B":
                        check(key == controls[k, str(i)], "010B original")
                    meta = {
                        "body": "O",
                        "structure": "O",
                        "parent": "O",
                        "mapping": "O",
                        "start": NA,
                        "end": NA,
                        "direct": NA,
                        "anchor_before": NA,
                        "anchor_after": NA,
                    }
                    if item:
                        evidence = s[item["start"] : item["end"]]
                        meta.update(
                            {
                                x: item[x]
                                for x in ("body", "structure", "parent", "start", "end")
                            }
                        )
                        meta.update(
                            mapping="|".join(item["mapping"]),
                            direct=int(any(item["marker"] in w for w in visible)),
                            anchor_before=int(any(evidence in w for w in orig)),
                            anchor_after=int(
                                any(evidence in w.replace("**", "") for w in visible)
                            ),
                        )
                    j = dict(
                        family=k,
                        arm=arm,
                        q=i,
                        **meta,
                        **a,
                        key=key,
                        prompt=prompt,
                        spec=spec,
                        sources=len(a["parts"]),
                        numbers="|".join(a["target"]) or "NONE",
                        source_tokens="|".join(
                            str(units.count(x)) for x in a["parts"].values()
                        ),
                        present=int(bool(visible)),
                        target_tokens=sum(units.count(x) for x in visible),
                        omitted_chars=len(t) - len(visible[0]) if arm == "A" else NA,
                        comp_changed=comp,
                        other_owners_changed=owners,
                        changed=int(a["parts"] != base["parts"]),
                        target_changed=int(visible != orig),
                    )
                    if arm == "B" and item and first:
                        r = replay[item["body"], str(i)]
                        check(
                            all(
                                str(j[x]) == r[x]
                                for x in (
                                    "present",
                                    "rank",
                                    "used",
                                    "sources",
                                    "direct",
                                    "anchor_before",
                                    "anchor_after",
                                    "changed",
                                    "target_changed",
                                )
                            ),
                            "012 replay",
                        )
                    jobs.append(j)
    return jobs


B10_FILE = PRE.parent / "core-research010b/scores.csv"


def pins(batch):
    names = [
        "scripts/" + n + ".py"
        for n in (
            "geo009_run",
            "geo009_score",
            "geo010_score",
            "geo010_collect",
            "geo010b_run",
            "geo012_ops",
            "geo012_graph",
            "geo013_run",
            "geo013_verify",
            "geo013_score",
            "reproduce_cngeo_metric125",
            "bt4_slices",
            "bt5_env",
        )
    ]
    names += [
        "research/review/core-research013/protocol.md",
        "research/results/core-research012/offers.csv",
        "research/results/core-research012/replay.csv",
        "src/geo/studio/bt5_gateway.py",
    ]
    if batch == "second":
        names += [
            "scripts/geo013_expand.py",
            "scripts/geo013_check.py",
            "research/review/core-research013/second.md",
        ]
    return {
        n: list(
            hashlib.sha256((old.ROOT / n).read_bytes().replace(b"\r\n", b"\n")).digest()
        )
        for n in names
    }


def where(j):
    for n, p in HISTORY.items():
        if (p / "answers" / (j["key"] + ".attempt")).exists():
            return n
    return "013"


def cached(j):
    dest = (HISTORY | {"013": WORK})[j["origin"]] / "answers"
    key = j["key"]
    check((dest / (key + ".attempt")).read_text(encoding="ascii") == key, "reservation")
    path = dest / (key + ".json")
    if not path.exists():
        return None
    return old.validate_cached(old.read(path), j["spec"])


def safe():
    check(
        BASE.is_absolute()
        and BASE.name == "geo009r1"
        and WORK.resolve() == BASE.resolve().parent / "geo013"
        and not WORK.is_symlink()
        and not WORK.resolve().is_relative_to(old.ROOT),
        "private workspace",
    )
    WORK.mkdir(exist_ok=True)
    old.space(WORK)


def frozen(batch):
    safe()
    jobs = old.read(WORK / (batch + ".json"))
    lock = old.read(OUT / (batch + "-lock.json"))
    check(
        lock == binding(batch, jobs)
        and old.read(WORK / (batch + "-seal.json")) == old.fingerprint(jobs),
        "freeze drift",
    )
    return jobs


def binding(batch, jobs):
    return {
        "batch": batch,
        "cap": CAP,
        "model": old.SECOND_MODEL,
        "model_pin": list(bytes.fromhex(old.SECOND_PIN)),
        "files": pins(batch),
        "plan": [public(j) for j in jobs],
    }


def freeze(batch):
    safe()
    data = panel()
    if batch == "first":
        jobs = matrix(data, initial(data))
        check(len(jobs) == 92, "92 slots")
        earlier = []
    else:
        from scripts.geo013_expand import select

        earlier = frozen("first")
        check((WORK / "first-done.json").exists(), "first unfinished")
        jobs = matrix(data, select(data, earlier), False)
    seen = {j["key"]: j["request"] for j in earlier}
    for j in jobs:
        j["origin"] = where(j)
        j["reuse"] = int(j["key"] in seen or j["origin"] != "013")
        j["request"] = seen.setdefault(j["key"], "Q" + str(len(seen) + 1))
        if j["origin"] != "013":
            check(cached(j) is not None, "historical record missing")
    check(
        len({j["key"] for j in earlier + jobs if j["origin"] == "013"}) <= CAP,
        "task cap",
    )
    old.seal(WORK / (batch + ".json"), jobs)
    old.seal(WORK / (batch + "-seal.json"), old.fingerprint(jobs))
    old.seal(OUT / (batch + "-lock.json"), binding(batch, jobs))
    print(batch, len(jobs), Counter((j["origin"], j["reuse"]) for j in jobs))


def collect(batch):
    from geo.studio import models8

    jobs = frozen("first")
    if batch == "second":
        check((WORK / "first-done.json").exists(), "first unfinished")
        jobs += frozen(batch)
    pending = [j for j in jobs if j["origin"] == "013"]
    approved = {j["key"] for j in pending}
    check(
        len(approved) <= CAP
        and all(p.stem in approved for p in (WORK / "answers").glob("*.attempt")),
        "shared cap",
    )
    if not (WORK / (batch + "-done.json")).exists():
        for _ in range(120):
            if (
                models8._memory()["available_mib"] >= 1152
                and models8._gpus()[0]["free_mib"] >= 5900
            ):
                break
            time.sleep(5)
        else:
            raise RuntimeError("resources")
        old.collect(WORK, batch, pending, Path(os.environ["GEO009_MODEL"]))
    record = old.read(WORK / (batch + "-done.json"))
    check(
        record["seen"]
        == len(approved)
        == len(list((WORK / "answers").glob("*.attempt")))
        <= CAP,
        "reserved count",
    )
    print(batch, record)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["freeze", "run"])
    p.add_argument("batch", choices=["first", "second"])
    args = p.parse_args()
    (freeze if args.mode == "freeze" else collect)(args.batch)
