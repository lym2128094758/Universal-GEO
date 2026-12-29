"""BT-12 fixed sample study. Freeze choice before loading labels."""

import os
import sys
from pathlib import Path

from geo.studio.bt2_engine import preview
from geo.studio.bt2_select import policies
from geo.studio.rd4_workbench import draft_prompt, eligible, strict
from scripts.bt_infer import local, search
from scripts.core002_generate import cached
from scripts.engine_v2_pool import pool as old_pool
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade
from scripts.rd4_models441 import serial

POLICY = {
    "version": "V4-BT002.2",
    "populations": {"natural": 148, "opportunity": 24},
    "primary": "natural hidden question 0 NEW vs COMMON_FIXED strictly correct cited fact, 2-sided exact p<.05 and positive difference",
    "secondary": [
        "NO_OP",
        "HISTORICAL_B1",
        "B9_FIXED",
        "rawGEO",
        "B9_FIXED vs E06_ALWAYS",
    ],
    "missing": "invalid parsed responses are failures with pairs both parsed separately",
    "other": "no added samples, no changes after unseal; optional second question descriptive",
    "setup": "Qwen2.5 1.5B, GE-02 256 tokens, paragraph, two cyclic distinct peers, prefer topic else fixed global cyclic order",
    "power": "Natural n=148. Pilot discordance 27/200. Paired bootstrap seed 74021.",
}
POLICY["power"] = (
    "n=148 natural. Pilot discordance 27/200. Percentile paired bootstrap 10000 seed 74021."
)


def dirs(study):
    return [study / n for n in ("natural", "opportunity")]


def scientific_files():
    source = Path("src/geo/studio")
    return sorted(
        [
            *source.glob("bt2_*.py"),
            *[
                source / f
                for f in (
                    "engine_v4.py",
                    "engine_v4_oava.py",
                    "engine_v4_plan.py",
                    "engine_v4_scope.py",
                    "fix001_qa.py",
                    "fix001_proof.py",
                    "fix001_pool.py",
                    "fix001_source.py",
                    "engine_v3_guard.py",
                    "core002_patch.py",
                    "v4_reward.py",
                )
            ],
            *map(
                Path,
                (
                    "scripts/bt2_trial.py",
                    "scripts/rd4_score471.py",
                    "scripts/bt_infer.py",
                    "scripts/rd4_matrix421.py",
                    "scripts/core002_generate.py",
                    "scripts/rd4_models441.py",
                    "src/geo/build_lab/mvp_engine.py",
                ),
            ),
        ]
    )


def study_lock(study):
    p = study.parents[1] / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json"
    return {
        "policy": POLICY,
        "cohorts": {k.name: file_hash(k / "protocol-v2-r1.json") for k in dirs(study)},
        "models": read(p),
        "ranking": os.environ["GEO_V4_REWARD_SHA256"],
        "code": {
            f.as_posix(): file_hash(f)
            for f in scientific_files()
            if f.name != "bt2_api.py"
        },
    }


def documents(p):
    config = read(p / "protocol-v2-r1.json")
    for name, digest in config["inputs"].items():
        if file_hash(p / "sealed" / name) != digest:
            raise ValueError("input drift")
    d = read(p / "sealed/design.json")
    assert len(d) == len({z["id"] for z in d}) == POLICY["populations"][p.name]
    return d


def freeze_study(study):
    rows = [r for p in dirs(study) for r in documents(p)]
    assert len({d["id"] for d in rows}) == len({d["text"] for d in rows}) == 172
    freeze(study, {"study-lock.json": study_lock(study)})


def other(d, group):
    same = [x for x in group if x["sector"] == d["sector"]]
    cyclic = lambda rows: rows[rows.index(d) + 1 :] + rows[: rows.index(d)]
    q = cyclic(same)
    q += [x for x in cyclic(group) if x["sector"] != d["sector"]]
    assert len(q) >= 2 and d not in q
    return {f"C{i}": r["text"] for i, r in enumerate(q[:2])}


def prepare(study):
    gate = read(study / "execution-gate.json")
    if gate["state"] != "READY":
        raise ValueError("development qualification does not support opening the study")
    prior = study.parents[1] / "GEO-AUTONOMOUS-RD-004"
    model = read(study / "study-lock.json")["models"]["qwen25_15b"]

    def run(name, client):
        if name != "qwen25_15b":
            return
        for p in dirs(study):
            docs = documents(p)
            seals = {}
            for d in docs:
                if (study / "STOP").exists():
                    raise SystemExit("STOP before opening outcomes")
                k = d["id"]
                dest = p / "chosen" / (k + ".json")
                if not dest.exists():
                    t = d["text"]
                    qs = d["questions"]
                    work = eligible(t, qs)
                    raw = t
                    state = "NO_SLOT"
                    req = None
                    if work["choices"]:
                        u = work["choices"][0]
                        receipt = cached(
                            p,
                            client,
                            model,
                            "geo",
                            draft_prompt(work, {"index": 0}, "geo"),
                            256,
                            k,
                        )
                        req = receipt["key"]
                        state = "INVALID"
                        try:
                            answer = strict(receipt["raw"])
                            if (
                                receipt["finish"] == "stop"
                                and set(answer) == {"text"}
                                and isinstance(answer["text"], str)
                            ):
                                a, b = u["span"]
                                raw = t[:a] + answer["text"] + t[b:]
                                state = "UNPROVEN"
                        except (TypeError, ValueError, KeyError, RecursionError):
                            pass
                    z = preview(t, qs, article_id=k, external={"A2": {"text": raw}})
                    choices, diag = policies(z, k)
                    c = {r["id"]: r for r in z["candidates"]}
                    variants = {n: c[x]["text"] for n, x in choices.items()}
                    b1 = old_pool(d)["options"].get("A3")
                    variants["HISTORICAL_B1"] = b1["text"] if b1 and b1["ranked"] else t
                    variants["rawGEO"] = raw
                    variants.update(
                        {
                            "candidate:" + r["id"]: r["text"]
                            for r in c.values()
                            if r["rankable"] and r["id"] != "noop"
                        }
                    )
                    freeze(
                        dest.parent,
                        {
                            dest.name: {
                                "preview": z,
                                "decisions": choices,
                                "versions": variants,
                                "rank": diag,
                                "ordinary": {"state": state, "request": req},
                            }
                        },
                    )
                seals[k] = file_hash(dest)
                print(p.name, k, flush=True)
            if not any(
                any(
                    r["eligible"] and r["substantive"]
                    for r in read(p / "chosen" / (k + ".json"))["preview"]["candidates"]
                )
                for k in seals
            ):
                raise RuntimeError("no substantive candidates, stop before outcomes")
            freeze(p, {"selection-lock.json": seals})

    serial(prior, Path(os.environ["GEO_MVP_SMALL_MODEL"]), run)


def validated(p):
    d = documents(p)
    wanted = {r["id"]: file_hash(p / "chosen" / (r["id"] + ".json")) for r in d}
    if wanted != read(p / "selection-lock.json"):
        raise ValueError("selection drift")
    return d


def answers(study):
    if read(study / "execution-gate.json")["state"] != "READY":
        raise ValueError("study remains sealed")
    for p in dirs(study):
        validated(p)
    for p in dirs(study):
        group = validated(p)
        truth = read(p / "sealed/hidden-local.json")

        def run(ask, p=p, group=group, truth=truth):
            for doc in group:
                if (study / "STOP").exists():
                    raise SystemExit("STOP")
                k = doc["id"]
                name = k + ".json"
                dest = p / "qwen25_15b" / name
                if dest.exists():
                    continue
                obj = read(p / "chosen" / name)
                out = []
                for pos, ref in enumerate(truth[k]["hidden"][:2]):
                    memo = {}
                    for arm, v in obj["versions"].items():
                        if v not in memo:
                            snap = search(v, other(doc, group), ref)
                            res = ask(k, snap, ref)
                            pack = [
                                (snap["roles"][i], txt)
                                for i, txt in snap["parts"].items()
                                if snap["roles"][i].startswith("T")
                            ]
                            memo[v] = res | {"complete": grade(pack, ref)["joint"]}
                        out.append(
                            {
                                "family": k,
                                "role": pos,
                                "arm": arm,
                                "changed": int(v != doc["text"]),
                            }
                            | memo[v]
                        )
                freeze(dest.parent, {name: out})
                print(p.name, k, len(out), flush=True)

        local(study.parents[1], p, run)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    phase = sys.argv[2]
    if phase == "register":
        freeze_study(root)
    else:
        if study_lock(root) != read(root / "study-lock.json"):
            raise ValueError("software drift")
        {"prepare": prepare, "answers": answers}[phase](root)
