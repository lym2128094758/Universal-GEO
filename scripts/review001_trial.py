"""Lock all review options before decrypt-free, offline third-question scoring."""

import os
import sys
from pathlib import Path

from geo.studio.bt5_gateway import atomic, fingerprint
from geo.studio.bt5_workbench import _check, _vetoes
from geo.studio.review001 import alternatives, recommend, verify
from scripts.bt4_understanding import write_csv
from scripts.bt5_drafts import grams, norm
from scripts.bt5_experiment import MODEL, first_failure, prompt
from scripts.bt5_hidden import answer, contexts, score
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_models441 import serial
from scripts.review001_control import inputs, paths, pins

ARMS = ("ORIGINAL", "MID", "FOCUS", "MOVE", "GEO", "PICK")
VIEWS = ("raw", "preview", "technical")


def locate(root):
    panel, cache, prior = paths(root)
    data, model = inputs(root)
    control = read(panel / "control.json")
    if control["version"] != model or pins(control["sources"]) != control["sources"]:
        raise ValueError("control drift")
    cfg = {
        "model": model,
        "files": pins(
            [
                "scripts/review001_trial.py",
                "scripts/bt5_hidden.py",
                "scripts/bt5_env.py",
                "src/geo/studio/bt5_workbench.py",
                "src/geo/studio/review001.py",
                "src/geo/studio/bt5_safety.py",
                "src/geo/studio/core002_patch.py",
                "src/geo/studio/bt4_routing.py",
            ]
        ),
        "seals": {
            p: file_hash(panel / p)
            for p in ["protocol.json", "control.json", "control-lock.json"]
        },
    }
    return panel, cache, prior, data, control, cfg


def choose(d, ctrl):
    s, qs = d["text"], d["questions"]
    plans = alternatives(s, qs)
    vetoes = _vetoes(s, qs)
    rows = {}
    for name in ARMS[:-1]:
        plan = plans.get(name)
        if plan and not verify(s, qs, plan):
            raise ValueError("detached proposal")
        t = ctrl["text"] if name == "GEO" else plan["text"] if plan else s
        status = (
            ctrl["status"]
            if name == "GEO"
            else "generated"
            if plan
            else "identity"
            if name == "ORIGINAL"
            else "no_slot"
        )
        state = "MISSING" if not t else "UNCHANGED"
        changed = bool(t and t != s)
        reasons = []
        technical = False
        alerts = []
        if changed:
            r = _check(s, t, qs, vetoes)
            state = r["state"]
            proof = r["proof"]
            route = proof["technical_route"]
            technical = (
                state == "REVIEW_REQUIRED"
                and proof["state"] == "AUTO_PASS"
                and route["legacy"] == route["legacy_wp13"] == "PASS"
            )
            reasons = proof["reasons"]
            alerts = [x["code"] for x in proof["clause_alerts"]]
        rows[name] = {
            "text": t,
            "state": state,
            "status": status,
            "method": name,
            "technical": technical,
            "review": state == "REVIEW_REQUIRED",
            "changed": changed,
            "reasons": reasons,
            "alerts": alerts,
            "tokens": ctrl["tokens"] if name == "GEO" else 0,
        }
    rows["PICK"] = rows[recommend(rows)].copy()
    return rows


def lock(root):
    panel, cache, _prior, data, ctrl, cfg = locate(root)
    freeze(panel, {"decision-config.json": cfg})
    hashes = {}
    manifest = read(panel / "control-lock.json")
    for d in data:
        k = d["id"]
        out = cache / "selected" / (k + ".json")
        p = cache / "control" / (k + ".json")
        if file_hash(p) != manifest[k]:
            raise ValueError("control content drift")
        h = read(p)
        instr = prompt(d["text"], d["questions"], "C", None)[0]
        if h["input"] != fingerprint([d, ctrl, instr]) or h["id"] != k:
            raise ValueError("control ownership")
        key = fingerprint([d, cfg, h])
        if not out.exists():
            atomic(out, {"key": key, "rows": choose(d, h)})
        obj = read(out)
        if obj["key"] != key or set(obj["rows"]) != set(ARMS):
            raise ValueError("stale choice")
        hashes[k] = file_hash(out)
        print(k, flush=True)
    freeze(panel, {"decisions.json": hashes})


def unlock(root):
    panel, cache, _prior, data, _ctrl, cfg = locate(root)
    if read(panel / "decision-config.json") != cfg:
        raise ValueError("algorithm drift")
    hashes = read(panel / "decisions.json")
    if len(hashes) != len(data):
        raise ValueError("incomplete decision lock")
    chosen = {}
    for d in data:
        k = d["id"]
        p = cache / "selected" / (k + ".json")
        if hashes[k] != file_hash(p):
            raise ValueError("choice drift")
        obj = read(p)
        h = read(cache / "control" / (k + ".json"))
        if obj["key"] != fingerprint([d, cfg, h]) or set(obj["rows"]) != set(ARMS):
            raise ValueError("choice binding")
        chosen[k] = obj["rows"]
    if (
        file_hash(panel / "held.json")
        != read(panel / "protocol.json")["files"]["held.json"]
    ):
        raise ValueError("evaluator drift")
    labels = read(panel / "held.json")
    if [x["id"] for x in labels] != list(chosen) or any(not x["refs"] for x in labels):
        raise ValueError("label keys")
    return data, chosen, labels, cfg


def evaluate(root):
    data, chosen, labels, cfg = unlock(root)
    _panel, cache, prior = paths(root)
    dest = next(root.glob("02_*"))
    ledger = []

    def work(model, client):
        if model != MODEL:
            return
        for d, z in zip(data, labels, strict=True):
            k = d["id"]
            s = d["text"]
            q = z["q"]
            refs = z["refs"]
            terms = grams(norm(q), 2)
            rivals = [
                x["text"]
                for x in sorted(
                    (a for a in data if a["id"] != k),
                    key=lambda a: (-len(terms & grams(norm(a["text"]), 2)), a["id"]),
                )[:2]
            ]
            grades = {}

            def evaluate_text(t, grades=grades, refs=refs, q=q, rivals=rivals, k=k):
                if t not in grades:
                    if t:
                        passages, names, m = contexts(t, q, rivals, refs)
                        receipt = answer(
                            q, passages, client, cfg["model"], cache / "answers"
                        )
                        if first_failure(receipt, cache / "answers"):
                            raise RuntimeError("restart answer " + k)
                        response = receipt["response"]
                        result = score(response, passages, names, refs)
                        grades[t] = {
                            "grade": result,
                            "receipt": receipt["key"],
                            "status": response["status"],
                            "used": m["used"],
                        }
                    else:
                        grades[t] = {
                            "grade": score({"status": "missing"}, {}, {}, []),
                            "receipt": "",
                            "status": "missing",
                            "used": "",
                        }
                return grades[t]

            for name, row in chosen[k].items():
                for view in VIEWS:
                    t = (
                        row["text"]
                        if view == "raw"
                        or row["review" if view == "preview" else "technical"]
                        else s
                    )
                    result = evaluate_text(t)
                    ledger.append(
                        {
                            "id": k,
                            "arm": name,
                            "view": view,
                            "method": row["method"],
                            "state": row["state"],
                            "generation": row["status"],
                            "generated": int(row["changed"]),
                            "review": int(row["review"]),
                            "technical": int(row["technical"]),
                            "changed": int(bool(t and t != s)),
                            "reply": result["status"],
                            "used": result["used"],
                            "alerts": "|".join(row["alerts"]),
                            "tokens": row["tokens"],
                            **result["grade"],
                        }
                    )
            atomic(
                cache / "graded" / (k + ".json"),
                [{"body": fingerprint(t), **g} for t, g in grades.items()],
            )
            print(k, len(grades), flush=True)

    serial(prior, Path(os.environ["GEO_MVP_SMALL_MODEL"]), work)
    if len(ledger) != 2880:
        raise ValueError("incomplete trial")
    write_csv(dest / "ledger.csv", ledger)


if __name__ == "__main__":
    {"lock": lock, "score": evaluate}[sys.argv[1]](Path(sys.argv[2]))
