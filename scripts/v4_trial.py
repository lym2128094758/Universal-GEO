"""One-pass V4-R1 sealed study. Separate supplement. Never fit on held-out outcomes."""

import os
import sys
from collections import Counter
from pathlib import Path

from geo.studio.core002_patch import check
from geo.studio.engine_v4 import optimize
from geo.studio.engine_v4_decision import decide
from geo.studio.v4_reward import predict
from scripts.bt_infer import local, peers, search
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade

FILES = [
    "scripts/v4_trial.py",
    "scripts/v4_reference.py",
    "scripts/rd4_score471.py",
    "scripts/rd4_matrix421.py",
    "scripts/bt_infer.py",
    "scripts/core002_generate.py",
    "scripts/engine_v2_search.py",
    "src/geo/build_lab/mvp_engine.py",
    "src/geo/studio/engine_v4.py",
    "src/geo/studio/engine_v4_decision.py",
    "src/geo/studio/engine_v4_oava.py",
    "src/geo/studio/engine_v3_guard.py",
    "src/geo/studio/engine_v3_lab.py",
    "src/geo/studio/v4_reward.py",
    "src/geo/studio/rd4_interventions.py",
    "src/geo/studio/core002_patch.py",
]


def designs(p):
    cfg = read(p / "protocol-v2-r1.json")
    if not all(file_hash(p / "sealed" / k) == h for k, h in cfg["inputs"].items()):
        raise ValueError("input mismatch")
    docs = read(p / "sealed/design.json")
    assert len(docs) == len({d["id"] for d in docs}) == len(cfg["split"])
    return docs


def choose(d, old, ordinary):
    t = d["text"]
    qs = d["questions"]
    result = optimize(t, qs)
    rules = decide(result)
    rows = {r["id"]: r for r in result["candidates"]}
    assert rules["winners"]["constrained"] == result["selected_id"]
    versions = old | {
        "NO_OP": t,
        "rawPlain": ordinary["A1"]["text"],
        "rawGEO": ordinary["A2"]["text"],
    }
    versions["V4"] = rows[result["selected_id"]]["text"]
    for name, rule in rules["winners"].items():
        versions["rule-" + name] = rows[rule]["text"]
    qualified = {r["text"] for r in rows.values() if r["eligible"]}
    for name in ("rawGEO", "rawPlain", "rawE06", "V1", "V2", "V3", "A3", "V4"):
        body = versions[name]
        versions["common-" + name] = body if body in qualified else t
    for op, r in rows.items():
        if r["eligible"]:
            r["prediction"] = predict(t, qs, r["text"], "A0" if op == "noop" else op)
    valid = [
        r for r in rows.values() if r.get("prediction", {}).get("state") == "SHADOW"
    ]
    if not valid:
        raise RuntimeError("shadow model unavailable")
    winner = max(valid, key=lambda r: (r["prediction"]["expected_gain"], -r["cost"]))
    versions["learned"] = winner["text"]
    versions["combo"] = (
        rows["joint"]["text"] if rows.get("joint", {}).get("eligible") else t
    )
    versions["simple"] = (
        rows["E06"]["text"] if rows.get("E06", {}).get("eligible") else t
    )
    return {
        "versions": versions,
        "preview": result,
        "decisions": rules,
        "learned": winner["id"],
        "ordinary": {k: v["state"] for k, v in ordinary.items()},
        "audits": {
            k: check(t, v, qs)
            for k, v in versions.items()
            if k in ("rawGEO", "rawPlain", "A3", "V4", "V3", "rawE06")
        },
    }


def manifest(p):
    model = p.parents[1] / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json"
    return {
        "code": {k: file_hash(Path(k)) for k in FILES},
        "study": {
            k: file_hash(p / k)
            for k in (
                "preregistration.json",
                "reference-lock.json",
                "protocol-v2-r1.json",
            )
        },
        "models": read(model),
        "reward": os.environ["GEO_V4_REWARD_SHA256"],
        "policy": "Visible-only, WP13 + independent check + typed replay, no proxy loss, maximize mean then lowest cost. Common policy needs matching replayable eligible output. No optimizer can select oracle.",
    }


def prepare(p):
    docs = designs(p)
    assert (
        file_hash(Path(os.environ["GEO_V4_REWARD_PATH"]))
        == os.environ["GEO_V4_REWARD_SHA256"]
    )
    binding = manifest(p)
    freeze(p, {"software.json": binding})
    pins = read(p / "reference-lock.json")
    for d in docs:
        if (p / "STOP").exists():
            return
        f = d["id"] + ".json"
        assert file_hash(p / "reference" / f) == pins[d["id"]]
        if not (p / "chosen" / f).exists():
            result = choose(d, read(p / "reference" / f), read(p / "ordinary" / f))
            freeze(p / "chosen", {f: result})
        print(f, flush=True)
    assert binding == manifest(p)
    freeze(
        p,
        {
            "selection-lock.json": {
                d["id"]: file_hash(p / "chosen" / (d["id"] + ".json")) for d in docs
            }
        },
    )


def verified(p):
    docs = designs(p)
    assert manifest(p) == read(p / "software.json")
    pins = read(p / "selection-lock.json")
    assert len(pins) == len(docs) and all(
        file_hash(p / "chosen" / (d["id"] + ".json")) == pins[d["id"]] for d in docs
    )
    return docs


def answers(p, model):
    docs = verified(p)
    labels = read(p / "sealed/hidden-local.json")

    def run(ask):
        counts = Counter()
        for d in docs:
            if (p / "STOP").exists():
                return
            k = d["id"]
            counts[d["sector"]] += 1
            if model == "qwen3_8b" and counts[d["sector"]] > 6:
                continue
            f = k + ".json"
            if (p / model / f).exists():
                continue
            variants = read(p / "chosen" / f)["versions"]
            rows = []
            for i, ref in enumerate(
                labels[k]["hidden"][: 2 if model == "qwen25_15b" else 1]
            ):
                memo = {}
                for arm, t in variants.items():
                    if t not in memo:
                        snap = search(t, peers(d, docs), ref)
                        z = ask(k, snap, ref)
                        parts = [
                            (snap["roles"][j], s)
                            for j, s in snap["parts"].items()
                            if snap["roles"][j].startswith("T")
                        ]
                        memo[t] = z | {"complete": grade(parts, ref)["joint"]}
                    rows.append(
                        dict(
                            arm=arm,
                            family=k,
                            role=i,
                            changed=int(t != d["text"]),
                            **memo[t],
                        )
                    )
            freeze(p / model, {f: rows})
            print(model, k, len(rows), flush=True)

    local(p.parents[1], p, run, model)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    if sys.argv[2] == "prepare":
        prepare(root)
    else:
        answers(root, sys.argv[2])
