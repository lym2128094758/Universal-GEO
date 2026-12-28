"""Preregistered natural held-out trial. No user or training writes."""

import os
import sys
from collections import Counter
from pathlib import Path

from geo.build_lab.mvp_engine import profile, prompt, retrieve
from geo.studio.engine_v1 import OBJECTIVES, compile_plan
from geo.studio.engine_v3_lab import experiment
from scripts.core002_generate import cached
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade, split
from scripts.rd4_models441 import serial
from scripts.rd4_score471 import score


def select(d):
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
    z = experiment(p, [], "auto")
    return z["chosen"], {
        "selection": z["reason"],
        "generated": z["raw"],
        "eligible": [r["op"] for r in z["rows"] if r["eligible"]],
        "diagnostics": [
            {
                "op": r["op"],
                "gain": r["gain"],
                "wp13": r["gate"]["wp13"],
                "proof": r["gate"]["shadow"],
            }
            for r in z["rows"]
        ],
    }


def run(root, mode):
    prior = root.parents[1] / "GEO-AUTONOMOUS-RD-004"
    cfg = read(root / "protocol-v2-r1.json")
    for name, h in cfg["inputs"].items():
        if file_hash(root / "sealed" / name) != h:
            raise ValueError("sealed inputs")
    docs = read(root / "sealed/design.json")
    ids = [d["id"] for d in docs]
    if len(set(ids)) != len(ids) or len(ids) != 180:
        raise ValueError("families")
    folder = root / "choices3"
    if mode == "lock":
        lock = read(root / "choices-lock.json")
        for d in docs:
            k = d["id"]
            f = root / "choices" / (k + ".json")
            if file_hash(f) != lock[k]:
                raise ValueError("design arms")
            base = read(f)
            texts = {
                a: base["texts"][a] for a in ("A0", "A3", "A4", "A7", "rawA2", "A2")
            }
            texts["V3"], diag = select(d)
            freeze(
                folder,
                {
                    f.name: {
                        "texts": texts,
                        "choices": base["choices"] | {"V3": diag["selection"]},
                        "diag": diag,
                    }
                },
            )
            print(k, flush=True)
        pin = {k: file_hash(folder / (k + ".json")) for k in ids}
        freeze(
            root,
            {
                "choices3-lock.json": pin,
                "V3-protocol.json": {
                    "n": 180,
                    "version": 1,
                    "source": "DRCD",
                    "inputs": cfg["inputs"],
                    "choices": pin,
                    "code": {
                        x: file_hash(Path(x))
                        for x in [
                            "scripts/engine_v3_trial.py",
                            "src/geo/studio/engine_v3_lab.py",
                            "src/geo/studio/engine_v3_guard.py",
                            "scripts/rd4_score471.py",
                        ]
                    },
                    "primary": "first hidden natural query, Qwen2.5 1.5B GE-02 paragraph 256, two cyclic same-topic competitors, parsed failure counts as zero; adopted (strict citation) and correct, paired by family",
                    "comparisons": [["V3", a] for a in ("A0", "A3", "A7", "rawA2")]
                    + [["A7", "A0"]],
                    "analysis": "10 two-sided exact paired signs, Holm 0.05, paired percentile bootstrap 10000 seed 73027. Sensitivity parsed pairs only. MDE normal 80%. No post-hoc replacement.",
                    "secondary": "gated ordinary A2, A4, second available hidden, first two per topic Qwen3 8B, six engine retrieval only first two/topic. No business interpretation.",
                },
            },
        )
        return
    protocol = read(root / "V3-protocol.json")
    if protocol["inputs"] != cfg["inputs"] or any(
        file_hash(folder / (k + ".json")) != protocol["choices"][k] for k in ids
    ):
        raise ValueError("drift")
    if mode not in ("answers3", "answers8"):
        raise ValueError("mode")
    labels = read(root / "sealed/hidden-local.json")
    pins = read(prior / "protocols/RD4-P1/model_manifest.json")

    def process(m, client):
        if m != ("qwen3_8b" if mode == "answers8" else "qwen25_15b"):
            return
        seen = Counter()
        dest = root / mode
        dest.mkdir(exist_ok=True)
        for d in docs:
            k = d["id"]
            s = d["sector"]
            seen[s] += 1
            if (root / "STOP").exists():
                break
            f = dest / (k + ".json")
            if f.exists() or (mode == "answers8" and seen[s] > 2):
                continue
            group = [x for x in docs if x["sector"] == s]
            i = group.index(d)
            peers = {f"C{j}": group[(i + j + 1) % len(group)]["text"] for j in range(2)}
            results = []
            for role, ref in enumerate(
                labels[k]["hidden"][: 1 if mode == "answers8" else 2]
            ):
                for arm, t in read(folder / f.name)["texts"].items():
                    snap = retrieve(
                        profile("GE-02", budget=256, competitor_count=2),
                        ref["query"],
                        split(t) | peers,
                    )
                    snap.setdefault("condition", "positive")
                    receipt = cached(
                        root,
                        client,
                        pins[m],
                        "answer",
                        prompt(ref["query"], snap),
                        165,
                        k,
                    )
                    val = score(receipt["raw"], receipt["finish"], snap, ref)
                    target = grade(
                        [
                            (snap["roles"][j], x)
                            for j, x in snap["parts"].items()
                            if snap["roles"][j].startswith("T")
                        ],
                        ref,
                    )
                    results.append(
                        dict(
                            arm=arm,
                            role=role,
                            request=receipt["key"],
                            hit=target["hit"],
                            conditional=target["conditional"],
                            **{
                                x: val[x]
                                for x in (
                                    "correct",
                                    "adopted",
                                    "parsed",
                                    "scope",
                                    "fact",
                                )
                            },
                        )
                    )
            store(f, results)
            print(mode, k, flush=True)

    serial(prior, Path(os.environ["GEO_MVP_SMALL_MODEL"]), process)


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2])
