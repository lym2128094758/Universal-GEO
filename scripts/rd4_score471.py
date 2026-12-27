"""Post-generation scoring. Separate claim, source, exact quote and adoption denominators."""

import argparse
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from geo.studio.rd4_workbench import RISK, SCOPE, strict
from scripts.geo_research_runner import digest
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash
from scripts.rd4_matrix421 import family_stats, observe


def canonical(s):
    # Preserve signs, decimal points, units, negation, and internal whitespace.
    return unicodedata.normalize("NFC", s).strip().rstrip("。！？").strip().casefold()


def score(raw, finish, row, ref):
    parsed = False
    a = q = s = ""
    try:
        x = strict(raw)
        if (
            finish == "stop"
            and isinstance(x, dict)
            and set(x) == {"answer", "source", "quote"}
            and all(isinstance(t, str) for t in x.values())
        ):
            a, q, s = [x[k].strip() for k in ("answer", "quote", "source")]
            parsed = True
    except (ValueError, RecursionError, TypeError):
        pass
    exact = bool(q and s in row["parts"] and q in row["parts"][s])
    target = exact and row["roles"][s].startswith("T")
    abstain = parsed and not any([a, q, s])
    negative = row["condition"] == "negative"
    aliases = ref["answers"]
    fact = ref["fact"] or ""
    legal = aliases or [fact]
    required = set(SCOPE.findall(fact))
    complete = bool(fact and fact in q and all(v in q for v in required))
    answer = bool(canonical(a) and any(canonical(a) == canonical(v) for v in legal))
    extra = bool(RISK.search(a) and not RISK.search(fact))
    anchored = bool(exact and canonical(a) and canonical(a) in canonical(q))
    supported = bool(anchored and answer and not extra)
    cited = bool(target and supported and complete)
    return {
        "parsed": parsed,
        "abstain": abstain,
        "answer": a,
        "quote": q,
        "source": s,
        "named": bool(s),
        "exact": exact,
        "target": target,
        "supported": supported,
        "scope": complete and exact if required else None,
        "fact": complete and exact,
        "correct": abstain if negative else answer and not extra,
        "adopted": cited,
        "claim_unverified": bool(a and not supported),
        "attribution_error": bool(s and not exact),
        "quote_without_use": exact and not supported,
        "promise": extra,
        "endpoint": "refusal"
        if negative
        else "official"
        if aliases
        else "sentence_proxy",
    }


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[
            tuple(r[k] for k in ("model", "condition", "method", "arm", "endpoint"))
        ].append(r)
    return [
        {
            "model": m,
            "condition": c,
            "method": me,
            "arm": a,
            "endpoint": e,
            "n": len(group),
            **{
                k: sum(bool(r[k]) for r in group)
                for k in (
                    "parsed",
                    "correct",
                    "named",
                    "exact",
                    "target",
                    "fact",
                    "adopted",
                    "quote_without_use",
                    "attribution_error",
                    "claim_unverified",
                    "promise",
                    "abstain",
                )
            },
        }
        for (m, c, me, a, e), group in groups.items()
    ]


def main(root):
    folder = root / "BUILD-468"
    f = root / "BUILD-431/labels-local.json"
    assert file_hash(f) == read(root / "protocols/RD4-P1/dataset_manifest.json")[f.name]
    refs = read(f)
    panel = read(root / "protocols/RD4-P1/split_manifest.json")["panel"]
    rows = []
    hidden = []
    rewrites = []
    for name in ("qwen3_8b", "qwen25_15b"):
        allocated = read(folder / f"{name}-assignments-local.json")
        assert len(allocated) == 420
        for job in allocated:
            receipt = read(folder / name / f"{job['request']:05}.json")
            g = receipt["result"]
            if digest(g) != receipt["digest"] or g["kind"] != job["kind"]:
                raise ValueError("Broken generation receipt")
            k = job["family"]
            if job["kind"] == "question":
                try:
                    q = strict(g["raw"])["question"] if g["finish"] == "stop" else None
                except (ValueError, KeyError, TypeError):
                    q = None
                hidden.append(
                    {
                        "family": k,
                        "model": name,
                        "question": q,
                        "request": job["request"],
                        "gold": None,
                    }
                )
                continue
            ref = refs[k][job["qid"]]
            assert ref["query"] in g["prompt"] and (ref["kind"] == "abstain") == (
                job["condition"] == "negative"
            )
            result = score(g["raw"], g["finish"], job, ref)
            rows.append(
                {
                    **{
                        x: job[x]
                        for x in (
                            "family",
                            "qid",
                            "arm",
                            "method",
                            "condition",
                            "request",
                        )
                    },
                    "model": name,
                    **result,
                }
            )
        for i, k in enumerate(panel):
            r = read(root / f"BUILD-441/{name}/{i:05}.json")["result"]
            assert k == r["family"]
            base = observe(r["retained"], refs[k])["cells"]
            for arm in {"plain", "geo", "adapt", "ours", "ours/free"} | set(
                r["drafts"]
            ):
                v = r["drafts"].get(arm, {})
                t = v.get("text", r["retained"])
                cells = observe(t, refs[k])["cells"] if "text" in v else base
                rewrites.append(
                    {
                        "model": name,
                        "family": k,
                        "arm": arm,
                        "status": v.get("status", r["status"]),
                        "changed": "text" in v,
                        "metrics": family_stats(base, cells, refs[k]),
                        "cells": cells,
                    }
                )
    store(folder / "answers-local.json", rows)
    store(folder / "questions-local.json", hidden)
    store(
        folder / "rewrite-matrix-local.json",
        sorted(rewrites, key=lambda r: (r["model"], r["family"], r["arm"])),
    )
    store(folder / "aggregate.json", summarize(rows))
    print(len(rows), len(hidden), Counter(r["endpoint"] for r in rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    main(p.parse_args().root)
