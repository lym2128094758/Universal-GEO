"""Preregistered two-cohort comparison. Never opens test answers until both selections are frozen."""

import os
import shutil
import sys
from pathlib import Path

from geo.studio.engine_v4 import optimize
from geo.studio.fix001_pool import explain, profile_pool
from geo.studio.fix001_select import select
from scripts.bt_infer import local, peers, search
from scripts.engine_v2_pool import pool
from scripts.engine_v2_search import runs
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade
from scripts.v4_trial import designs

POLICY = {
    "version": "V4-FIX001.1",
    "n": {"natural": 200, "opportunity": 100},
    "primary": "natural, hidden 0, B8 vs B1, strict correct adoption. Two-sided exact paired p<.05 AND positive difference. One row per family.",
    "secondary": "natural hidden 0 B8 vs B0,rawGEO,R1,B3 Holm four comparisons. Opportunity and secondary questions descriptive only.",
    "inference": "Qwen2.5 1.5B, temperature 0 seed 137 GE-02 paragraph 256 two cyclic same-topic peers. Cache identical prompts. A1/A2 single-slot local generation. No raw feedback into training.",
    "missing": "invalid answer counted as unsuccessful, report complete pairs separately; absent secondary excluded. No analysis on incomplete cohorts.",
    "stop": "fixed 200 and 100, no additions; stop generation if only original rankable, record missed scope. No tuning after unsealing.",
    "choice": "B8 nonnegative per visible question and worst engine mean >= -0.01, maximize mean then worst then low cost. B1 historical A3 WP13+shadow. B12 measured after answers only.",
    "power": "historical discordance 34/260. Exact paired threshold via binomial conditional on discordance, target 80 percent. Percentile paired bootstrap 10000 seed 74021.",
    "coverage": "all winners and distinct L3 variants queried. Noneligible raw candidates remain isolated except registered historical controls. Upper bound only for measured variants.",
}
FILES = (
    [
        "scripts/" + n + ".py"
        for n in [
            "fix001_trial",
            "fix001_sample",
            "v4_trial",
            "engine_v2_search",
            "engine_v2_pool",
            "bt_infer",
            "rd4_matrix421",
            "rd4_score471",
            "core002_generate",
        ]
    ]
    + [
        "src/geo/studio/" + n + ".py"
        for n in [
            "fix001_pool",
            "fix001_proof",
            "fix001_qa",
            "fix001_source",
            "fix001_eligibility",
            "fix001_select",
            "engine_v4",
            "engine_v4_plan",
            "engine_v4_oava",
            "core002_patch",
        ]
    ]
    + ["src/geo/build_lab/mvp_engine.py"]
)


def dirs(root):
    return [next(root.glob(n + "_*")) for n in ("17", "18")]


def cohort(p):
    return "natural" if p.name.startswith("17_") else "opportunity"


def manifest(p):
    return {
        "protocol": POLICY,
        "cohort": cohort(p),
        "inputs": read(p / "protocol-v2-r1.json")["inputs"],
        "model": read(
            p.parents[1] / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json"
        ),
        "reward": os.environ["GEO_V4_REWARD_SHA256"],
        "code": {k: file_hash(Path(k)) for k in FILES},
    }


def register(root):
    pre = next(root.glob("16_*"))
    rows = []
    for p in dirs(root):
        for name in (
            "sealed/design.json",
            "sealed/keys-local.json",
            "sealed/hidden-local.json",
            "protocol-v2-r1.json",
            "pretrain-isolation.json",
        ):
            source = pre / cohort(p) / name
            dest = p / name
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, dest)
            assert file_hash(source) == file_hash(dest)
        docs = designs(p)
        assert len(docs) == POLICY["n"][cohort(p)]
        rows += docs
        freeze(p, {"preregistration.json": manifest(p)})
    assert len({x["text"] for x in rows}) == len({x["id"] for x in rows}) == 300
    freeze(
        pre,
        {
            "study.json": POLICY,
            "registration.json": {
                cohort(p): file_hash(p / "preregistration.json") for p in dirs(root)
            },
        },
    )


def choose(d, ordinary):
    t = d["text"]
    qs = d["questions"]
    z = profile_pool(t, qs, external=ordinary)
    choices, pred = select(z)
    by = {r["id"]: r for r in z["candidates"]}
    z["selected_id"] = choices["B8"]
    z["reason"] = explain(z, by[choices["B8"]])
    for k, v in pred.items():
        by[k]["prediction"] = v
    versions = {k: by[v]["text"] for k, v in choices.items()}
    fixed = pool(d)["options"].get("A3")
    versions["B1"] = fixed["text"] if fixed and fixed["ranked"] else t
    versions["rawGEO"] = ordinary["A2"]["text"]
    versions["rawPlain"] = ordinary["A1"]["text"]
    r1 = optimize(t, qs)
    versions["R1"] = next(
        r["text"] for r in r1["candidates"] if r["id"] == r1["selected_id"]
    )
    for k, r in by.items():
        if r["eligible"] and k != "noop":
            versions["candidate:" + k] = r["text"]
    return {
        "versions": versions,
        "preview": z,
        "decisions": choices,
        "ordinary": {k: x["state"] for k, x in ordinary.items()},
        "r1": r1["selected_id"],
    }


def checked(p):
    assert manifest(p) == read(p / "preregistration.json")
    assert file_hash(Path(os.environ["GEO_V4_REWARD_PATH"])) == manifest(p)["reward"]
    return designs(p)


def prepare(p):
    docs = checked(p)
    pins = {}
    qualified = 0
    for d in docs:
        if (p / "STOP").exists():
            return
        k = d["id"]
        f = k + ".json"
        dest = p / "chosen" / f
        if not dest.exists():
            result = choose(d, read(p / "ordinary" / f))
            freeze(dest.parent, {f: result})
        obj = read(dest)
        assert (
            obj["preview"]["original"] == d["text"]
            and obj["preview"]["questions"] == d["questions"]
        )
        qualified += any(
            r["eligible"] and r["text"] != d["text"]
            for r in obj["preview"]["candidates"]
        )
        pins[k] = file_hash(dest)
        print(k, len(pins), qualified, flush=True)
    assert qualified > 0, "no competing edits"
    freeze(p, {"selection-lock.json": pins})


def frozen(p):
    docs = checked(p)
    assert read(p / "selection-lock.json") == {
        d["id"]: file_hash(p / "chosen" / (d["id"] + ".json")) for d in docs
    }
    return docs


def answer(p):
    docs = frozen(p)
    labels = read(p / "sealed/hidden-local.json")

    def run(ask):
        for d in docs:
            if (p / "STOP").exists():
                return
            k = d["id"]
            f = k + ".json"
            folder = p / "qwen25_15b"
            if (folder / f).exists():
                continue
            rows = []
            variants = read(p / "chosen" / f)["versions"]
            for j, ref in enumerate(labels[k]["hidden"][:2]):
                memo = {}
                for arm, v in variants.items():
                    if v not in memo:
                        snap = search(v, peers(d, docs), ref)
                        a = ask(k, snap, ref)
                        parts = [
                            (snap["roles"][n], s)
                            for n, s in snap["parts"].items()
                            if snap["roles"][n].startswith("T")
                        ]
                        memo[v] = a | {"complete": grade(parts, ref)["joint"]}
                    rows.append(
                        dict(
                            family=k,
                            role=j,
                            arm=arm,
                            changed=int(v != d["text"]),
                            **memo[v],
                        )
                    )
            freeze(folder, {f: rows})
            print(k, len(rows), flush=True)

    local(p.parents[1], p, run)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    mode = sys.argv[2]
    if mode == "register":
        register(root)
    elif mode == "answers":
        for p in dirs(root):
            frozen(p)
        for p in dirs(root):
            answer(p)
    else:
        for p in dirs(root):
            checked(p)
            if mode == "ordinary":
                runs(p, "ordinary")
            elif mode == "prepare":
                prepare(p)
            else:
                raise ValueError("unknown phase")
