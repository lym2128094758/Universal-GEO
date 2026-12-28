"""Rebuild dated V2 development alternatives and observe one real local answer per distinct prompt."""

import json
import os
import sys
from pathlib import Path
from statistics import mean

from geo.build_lab.mvp_engine import profile, prompt, retrieve
from geo.build_strategy import fingerprint
from geo.studio.engine_shadow import features
from geo.studio.engine_v3_lab import experiment
from scripts.core002_generate import cached
from scripts.core002_pool import contributions
from scripts.engine_v3_cases import make
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade, split
from scripts.rd4_models441 import serial
from scripts.rd4_score471 import score


def build(root, dest, weights):
    prior = root.parents[1] / "GEO-AUTONOMOUS-RD-004"
    config = read(root / "protocol-v2-r1.json")
    assert all(file_hash(root / "sealed" / k) == v for k, v in config["inputs"].items())
    lock = read(root / "pools-lock.json")
    docs = [
        d
        for d in read(root / "sealed/design.json")
        if config["split"][d["id"]] == "test"
    ]
    assert len(docs) == 120 and all(d["id"].startswith("V") for d in docs)
    f = dest / "dev"
    f.mkdir(exist_ok=True, parents=True)
    for d in docs:
        k = d["id"]
        t = d["text"]
        qs = d["questions"]
        path = root / "pool1" / (k + ".json")
        assert file_hash(path) == lock[k]
        old = read(path)
        items = {}
        known = set()

        def add(name, v, family, allowed, items=items, known=known, t=t, qs=qs):
            if v in known:
                return
            if allowed:
                known.add(v)
            size = features(t, qs, v, "A3" if name == "A3" else "A6")
            proxy = contributions(v, qs)
            items[name] = {
                "method": family,
                "text": v,
                "allowed": allowed,
                "features": [
                    *size,
                    *[int(family == a) for a in ("QA", "LEAD", "BIND", "ORIGINAL")],
                    mean(proxy),
                    min(proxy),
                ],
            }

        for a, x in sorted(old["options"].items()):
            if x["ranked"]:
                assert x["gate"] == x["wp"] == "PASS"
                add(a, x["text"], "ORIGINAL" if a == "A0" else "QA", True)
        lab = experiment(make(k, t, qs), [], "auto", 3)
        for i, r in enumerate(lab["rows"]):
            op = r["gate"]["operation"]
            if (
                op in ("lead", "bind_block", "qa", "faq", "long_qa")
                and len(r["ids"]) == 1
            ):
                add(
                    "research" + str(i),
                    r["text"],
                    {"lead": "LEAD", "bind_block": "BIND"}.get(op, "QA"),
                    r["gate"]["eligible"],
                )
        freeze(
            f, {path.name: {"items": items, "rule": old["new"], "sector": d["sector"]}}
        )
    freeze(
        dest,
        {"dev-lock.json": {d["id"]: file_hash(f / (d["id"] + ".json")) for d in docs}},
    )
    labels = read(root / "sealed/hidden-local.json")
    pins = read(prior / "protocols/RD4-P1/model_manifest.json")
    folder = dest / "observed"
    folder.mkdir(exist_ok=True)

    def run(m, client):
        if m != "qwen25_15b":
            return
        for d in docs:
            k = d["id"]
            s = d["sector"]
            path = f / (k + ".json")
            target = folder / path.name
            if target.exists():
                continue
            assert file_hash(path) == read(dest / "dev-lock.json")[k]
            group = [x for x in docs if x["sector"] == s]
            i = group.index(d)
            peers = {f"C{j}": group[(i + j + 1) % len(group)]["text"] for j in range(2)}
            ref = labels[k]["hidden"][0]
            rows = []
            block = read(path)
            for a, r in block["items"].items():
                if not r["allowed"]:
                    continue
                snap = retrieve(
                    profile("GE-02", budget=256, competitor_count=2),
                    ref["query"],
                    split(r["text"]) | peers,
                )
                snap.setdefault("condition", "positive")
                msg = prompt(ref["query"], snap)
                key = fingerprint(
                    json.dumps(
                        [pins[m], "answer", msg, 165, 137, 0], ensure_ascii=False
                    )
                )
                legacy = root / "cache" / (key + ".json")
                receipt = cached(
                    root if legacy.exists() else dest,
                    client,
                    pins[m],
                    "answer",
                    msg,
                    165,
                    k,
                )
                y = score(receipt["raw"], receipt["finish"], snap, ref)
                u = grade(
                    [
                        (snap["roles"][j], v)
                        for j, v in snap["parts"].items()
                        if snap["roles"][j].startswith("T")
                    ],
                    ref,
                )
                rows.append(
                    {
                        "family": k,
                        "arm": a,
                        "topic": s,
                        "rule": a == block["rule"],
                        "method": r["method"],
                        "x": r["features"],
                        "request": key,
                        "prior": legacy.exists(),
                        "correct": int(y["correct"]),
                        "strict": int(y["adopted"]),
                        "parsed": int(y["parsed"]),
                        "hit": u["hit"],
                        "business": None,
                    }
                )
            base = next(x for x in rows if x["arm"] == "A0")
            for x in rows:
                x["y"] = (
                    x["correct"] + x["strict"] - base["correct"] - base["strict"]
                ) / 2
            store(target, rows)
            print(k, len(rows), flush=True)

    serial(prior, weights, run)


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), Path(os.environ["GEO_MVP_SMALL_MODEL"]))
