"""Historical CMRC robustness panel; previously indexed and never called fresh."""

import random
import sys
from pathlib import Path

from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_sources431 import FORBID, norm, official


def select(base, out):
    src = base / "GEO-REAL-001/raw/cmrc/squad-style-data/cmrc2018_train.json"
    old = read(base / "GEO-MVP-001/inputs/batch.json")
    seen = {norm(d["title"]) for d in old}
    text = {norm(d["text"]) for d in old}
    used = {norm(q) for d in old for q in d["queries"]}
    for folder in [
        next(base.glob(k))
        for k in (
            "GEO-ENGINE-V1/03_*/sealed",
            "GEO-ENGINE-V2/10_*/sealed",
            "GEO-ENGINE-V3/18_*/sealed",
            "GEO-BREAKTHROUGH-001/11_*/sealed",
        )
    ]:
        seen.update(norm(x["title"]) for x in read(folder / "keys-local.json").values())
        text.update(norm(x["text"]) for x in read(folder / "design.json"))
        used.update(
            norm(x["query"])
            for v in read(folder / "hidden-local.json").values()
            for j in ("design", "hidden")
            for x in v[j]
        )
    data = list(official(read(src), "DRCD"))
    random.Random(18501).shuffle(data)
    docs = []
    refs = {}
    keys = {}
    sha = file_hash(src)
    for title, t, qs in data:
        if (
            norm(title) in seen
            or norm(t) in text
            or len(qs) < 3
            or len(t) < 190
            or FORBID.search(t)
            or any(
                FORBID.search(q["query"]) or norm(q["query"]) in used for q in qs[:4]
            )
        ):
            continue
        k = f"C{len(docs) + 1:03}"
        for x in qs:
            x["origin"] = "DATASET_CMRC"
        docs.append(
            {
                "id": k,
                "sector": "CMRC",
                "group": "CMRC",
                "text": t,
                "questions": [u["query"] for u in qs[:2]],
                "panel": False,
                "vector": False,
            }
        )
        refs[k] = {"design": qs[:2], "hidden": qs[2:4]}
        keys[k] = {"title": title, "source": sha}
        seen.add(norm(title))
        text.add(norm(t))
        used.update(norm(q["query"]) for q in qs[:4])
        if len(docs) == 24:
            break
    assert len(docs) == 24
    folder = out / "sealed"
    freeze(
        folder,
        {"design.json": docs, "hidden-local.json": refs, "keys-local.json": keys},
    )
    freeze(
        out,
        {
            "protocol-v2-r1.json": {
                "inputs": {p.name: file_hash(p) for p in folder.glob("*.json")},
                "split": {d["id"]: "test" for d in docs},
                "historical_indexed": True,
            }
        },
    )
    print(len(docs))


if __name__ == "__main__":
    select(*map(Path, sys.argv[1:]))
