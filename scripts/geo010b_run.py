"""010B frozen local natural retrieval matrix. No labels or historical scores."""

import argparse
import hashlib
import os
import re
from pathlib import Path

from scripts.geo010_collect import BASE, PANEL, marked, old
from scripts.geo010_collect import WORK as PREV

OUT = old.OUT.parent / "core-research010b"
WORK = BASE.parent / "geo010b"
CAP = 760
need = old.require


def sentences(text):
    return [
        x for x in re.findall(r"[^。！？]*[。！？]+\s*|[^。！？]+$", text) if x.strip()
    ]


def sentence_pack(units, documents, ranked, expand):
    result = []
    used = set()
    remaining = 256
    for key in ranked:
        k, i = key.split(".")
        if k in used:
            continue
        i = int(i)
        spans = documents[k]
        chosen = spans[i]
        if units.count(chosen) > remaining:
            continue
        if expand:
            if i > 0 and units.count(spans[i - 1] + chosen) <= min(remaining, 160):
                chosen = spans[i - 1] + chosen
            if i + 1 < len(spans) and units.count(chosen + spans[i + 1]) <= min(
                remaining, 160
            ):
                chosen += spans[i + 1]
        result.append((k, chosen))
        remaining -= units.count(chosen)
        used.add(k)
        if not remaining or len(result) == 5:
            break
    return result


def blocks(docs, units):
    return {
        f"{k}.{i:03}": s
        for k, d in docs.items()
        for i, s in enumerate(x for x in units.chunks(d, 256, "paragraph") if x.strip())
    }


def retrieve(q, pool, units):
    ranked = [x["key"] for x in old.rank(q, pool, None)["bm25"]]
    parts = old.packed(units, pool, ranked, 256)[0][:5]
    return [(k.split(".")[0], v) for k, v in parts]


def job(k, i, q, arm, parts, units):
    used = sum(units.count(v) for _, v in parts)
    need(0 < used <= 256 and 1 <= len(parts) <= 5, "budget")
    sources = {str(j + 1): v for j, (_, v) in enumerate(parts)}
    prompt, spec = marked(q, sources)
    return {
        "family": k,
        "q": i,
        "arm": arm,
        "parts": sources,
        "target": [str(j + 1) for j, (owner, _) in enumerate(parts) if owner == k],
        "used": used,
        "spec": spec,
        "prompt": prompt,
        "key": old.fingerprint(spec),
    }


def panel():
    need(
        BASE.is_absolute()
        and BASE.name == "geo009r1"
        and not WORK.is_symlink()
        and WORK.resolve() == BASE.resolve().parent / "geo010b"
        and not WORK.resolve().is_relative_to(old.ROOT),
        "path",
    )
    need(
        old.lock() == old.read(BASE / "frozen.json") == old.read(old.OUT / "lock.json"),
        "009 lock",
    )
    return {r["id"]: r for r in old.visible(PANEL, BASE)[0]}


def matrix():
    data = panel()
    units = old.tokenizer_units()
    docs = {k: x["text"] for k, x in data.items()}
    pool = blocks(docs, units)
    spans = {k: sentences(t) for k, t in docs.items()}
    single = {f"{k}.{i:03}": s for k, ss in spans.items() for i, s in enumerate(ss)}
    jobs = []
    for z in old.design()[:120]:
        k = z["family"]
        for i, q in enumerate(data[k]["questions"], 1):
            base = retrieve(q, pool, units)
            order = [x["key"] for x in old.rank(q, single, None)["bm25"]]
            for a in "BSN":
                parts = (
                    base
                    if a == "B"
                    else sentence_pack(units, spans, order, a == "N") or base
                )
                jobs.append(job(k, i, q, a, parts, units))
    need(len(jobs) == 720, "matrix")
    return jobs


def pin():
    files = [
        "scripts/geo010b_run.py",
        "scripts/geo010_collect.py",
        "scripts/geo009_run.py",
        "scripts/geo009_score.py",
        "scripts/geo010_score.py",
        "research/review/core-research010b/protocol.md",
    ]
    return {
        "cap": CAP,
        "files": {
            f: list(
                hashlib.sha256(
                    (old.ROOT / f).read_bytes().replace(b"\r\n", b"\n")
                ).digest()
            )
            for f in files
        },
    }


def freeze():
    jobs = matrix()
    WORK.mkdir(exist_ok=True)
    old.seal(OUT / "lock.json", pin())
    old.seal(WORK / "matrix.json", jobs)
    old.seal(WORK / "lock.json", {"pin": pin(), "matrix": old.fingerprint(jobs)})
    print(len(jobs), len({j["key"] for j in jobs}))


def frozen():
    panel()
    jobs = old.read(WORK / "matrix.json")
    need(
        old.read(WORK / "lock.json") == {"pin": pin(), "matrix": old.fingerprint(jobs)}
        and old.read(OUT / "lock.json") == pin(),
        "freeze",
    )
    return jobs


def home(j):
    prior = PREV / "answers"
    return prior if (prior / (j["key"] + ".attempt")).exists() else WORK / "answers"


def cached(j):
    key = j["key"]
    path = home(j)
    need((path / (key + ".attempt")).read_text(encoding="ascii") == key, "attempt")
    return old.validate_cached(old.read(path / (key + ".json")), j["spec"])


def collect(jobs, name):
    from geo.studio import models8

    need(0 < len(jobs) <= CAP, "010B cap")
    pending = []
    for j in jobs:
        if home(j) == PREV / "answers":
            cached(j)
        else:
            pending.append(j)
    need(len({j["key"] for j in pending}) <= CAP, "cap")
    receipt = WORK / (name + "-done.json")
    if not receipt.exists():
        old.space(WORK)
        for _ in range(60):
            if (
                models8._memory()["available_mib"] >= 1152
                and models8._gpus()[0]["free_mib"] >= 5900
            ):
                break
            old.time.sleep(5)
        old.collect(WORK, name, pending, Path(os.environ["GEO009_MODEL"]))
    record = old.read(receipt)
    need(
        record["seen"] == len({j["key"] for j in pending})
        and record["complete"] > 0
        and min(record["after"]) > 5 * 2**30,
        "receipt",
    )
    print(name, record["complete"], record["seen"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["freeze", "run"])
    if p.parse_args().mode == "freeze":
        freeze()
    else:
        batch = frozen()
        collect(batch[:72], "probe")
        collect(batch, "matrix")
