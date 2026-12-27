"""Read-only interventions, labels joined only after all candidate generation."""

import argparse
from collections import Counter
from pathlib import Path
from statistics import mean

import numpy as np

from geo.studio.rd4_interventions import arms
from geo.studio.rd4_workbench import SCOPE
from scripts.rd2_audit225 import fingerprint, read, store
from scripts.rd2_evaluate271 import pieces, rank, shown
from scripts.rd3_measure361 import clean
from scripts.rd3_runner import code_hash, execute, file_hash
from scripts.rd4_audit402 import holm


def metrics(values):
    a = np.asarray(values, dtype=float)
    if not len(a) or not np.isfinite(a).all():
        raise ValueError("Missing family")
    rng = np.random.default_rng(402)
    sample = rng.choice(a, size=(5000, len(a))).mean(axis=1)
    null = (rng.choice([-1, 1], size=(5000, len(a))) * a).mean(axis=1)
    return {
        "n": len(a),
        "mean": float(a.mean()),
        "ci": np.quantile(sample, [0.025, 0.975]).tolist(),
        "p": float((1 + np.count_nonzero(abs(null) >= abs(a.mean()) - 1e-12)) / 5001),
        "win": sum(int(v > 1e-12) for v in a),
        "loss": sum(int(v < -1e-12) for v in a),
    }


def split(t, mode="paragraph"):
    if mode == "sentence":
        import re

        parts = [
            s
            for p in t.split("\n\n")
            for s in re.split(r"(?<=[。！？])", p)
            if s.strip()
        ]
    else:
        parts = pieces(t, mode)
    return {f"T{i:04}": s for i, s in enumerate(parts) if s.strip()}


def grade(pack, label):
    if not label["fact"]:
        return {
            "hit": None,
            "context": None,
            "answer": None,
            "conditional": None,
            "joint": None,
        }
    chunks = [clean(s) for _, s in pack]

    def has(s):
        return any(clean(s) in part for part in chunks)

    sentence = label["fact"]
    required = set(SCOPE.findall(sentence))
    joint = has(sentence) and (
        not label.get("second_fact") or has(label["second_fact"])
    )
    return {
        "hit": int(has(sentence)),
        "context": int(has(label["context"])),
        "answer": int(any(has(s) for s in label["answers"]))
        if label["answers"]
        else None,
        "conditional": int(
            has(sentence)
            and any(
                clean(sentence) in part and all(s in part for s in required)
                for part in chunks
            )
        )
        if required
        else None,
        "joint": int(joint),
    }


def observe(t, labels, mode="paragraph", budget=256):
    chunks = split(t, mode)
    cells = []
    for ref in labels:
        order = [r["key"] for r in rank(ref["query"], chunks, None)["bm25"]]
        packed, used = shown(chunks, order, budget)
        cell = grade(packed, ref)
        target = clean(ref["fact"] or "")
        cell.update(
            used=used,
            order=order,
            context_bytes=[[k, len(s.encode())] for k, s in packed],
            position=next(
                (
                    i
                    for i, k in enumerate(order, 1)
                    if target and target in clean(chunks[k])
                ),
                None,
            ),
        )
        cells.append(cell)
    return {"chunks": len(chunks), "cells": cells}


def family_stats(base, now, refs):
    idx = [
        i
        for i, r in enumerate(refs)
        if r["origin"].startswith("DATASET_") or r["origin"] == "BODY_TEMPLATE"
    ]
    if len(idx) < 2 or idx[0] != 0:
        raise ValueError("No paired probes")
    ds = [now[i]["hit"] - base[i]["hit"] for i in idx]
    valid = sum(base[i]["hit"] for i in idx)
    return {
        "target": ds[0],
        "other": mean(ds[1:]),
        "net": mean(ds),
        "worst": min(ds),
        "negative": sum(v < 0 for v in ds[1:]) / (len(ds) - 1),
        "positive": sum(v > 0 for v in ds[1:]) / (len(ds) - 1),
        "coverage": mean(now[i]["hit"] for i in idx),
        "retention": sum(base[i]["hit"] * now[i]["hit"] for i in idx) / valid
        if valid
        else None,
        "context": mean(now[i]["context"] - base[i]["context"] for i in idx),
        "robust": int(min(ds) >= 0),
        "joint": int(min(ds) >= 0 and max(ds) > 0),
        "other_count": len(ds) - 1,
    }


def main(root):
    proto = root / "protocols/RD4-P1"
    out = root / "BUILD-421"
    manifest = read(proto / "dataset_manifest.json")
    corpus = root / "BUILD-431/articles-local.json"
    answers = root / "BUILD-431/labels-local.json"
    if any(file_hash(f) != manifest[f.name] for f in (corpus, answers)):
        raise ValueError("Inputs changed")
    version = code_hash(
        [
            Path(__file__),
            Path("scripts/rd3_runner.py"),
            Path("scripts/rd2_evaluate271.py"),
            Path("scripts/evaluate_real119.py"),
            Path("src/geo/studio/rd4_interventions.py"),
            Path("src/geo/studio/rd4_workbench.py"),
            Path("src/geo/studio/rd3_evidence.py"),
            *sorted(Path("src/geo/build_verify").glob("*.py")),
        ]
    )
    sign = {"code": version, "protocol": code_hash(sorted(proto.glob("*")))}
    docs = read(corpus)

    def generate(d):
        job, edits = arms(d["text"], d["queries"])
        return {"family": d["family"], "diagnosis": job, "edits": edits}

    generations = execute(out / "drafts", docs, sign, generate)
    refs = read(answers)

    def evaluate(i):
        r = generations[i]
        d = docs[i]
        key = d["family"]
        qs = refs[key]
        if r["family"] != key or [u["query"] for u in qs] != d["queries"]:
            raise ValueError("Wrong family")
        cache = {}
        result = {}
        for arm, v in r["edits"].items():
            if arm == "E11":
                continue
            t = v["text"]
            if t not in cache:
                cache[t] = observe(t, qs)
            cell = cache[t]
            result[arm] = {
                **cell,
                "version": fingerprint(t),
                "change": t != d["text"],
                "cost": v["cost"],
                "length": len(t),
                "safe": v["safe"],
                "status": v["status"],
            }
            result[arm]["metrics"] = family_stats(
                result["E00"]["cells"], cell["cells"], qs
            )
        return {
            "family": key,
            "group": d["group"],
            "partition": d["partition"],
            "results": result,
        }

    rows = execute(
        out / "matrix",
        list(range(len(docs))),
        sign | {"generation": code_hash(sorted((out / "drafts").glob("0????.json")))},
        evaluate,
    )
    summary = {}
    primary = []
    for g in sorted({r["group"] for r in rows}):
        group = [r for r in rows if r["group"] == g]
        summary[g] = {}
        for arm in rows[0]["results"]:
            versions = [r["results"][arm] for r in group]
            ms = [x["metrics"] for x in versions]
            summary[g][arm] = {
                "n": len(group),
                "changed": sum(v["change"] for v in versions),
                "safe": sum(v["safe"] for v in versions),
                "status": dict(Counter(v["status"] for v in versions)),
                **{
                    k: mean(vals)
                    if (vals := [v[k] for v in ms if v[k] is not None])
                    else None
                    for k in ms[0]
                },
            }
        primary.append(
            {
                "group": g,
                **metrics([r["results"]["E06"]["metrics"]["other"] for r in group]),
            }
        )
    holm(primary)
    store(out / "aggregate.json", summary)
    store(out / "primary.json", primary)
    print(primary)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    main(p.parse_args().root)
