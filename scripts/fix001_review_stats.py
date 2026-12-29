"""Audit private records and re-count only anonymized ratings for independent review."""

import json
import sys
from collections import Counter
from pathlib import Path

from geo.studio.fix001_review import DIMS, VERSION, digest, evaluate, parse
from scripts.bt_history import read, table, write
from scripts.v4_machine_review import put
from scripts.v4_review_stats import kappa

HIST = Path("research/review/engine-v4")
OUT = Path("research/review/engine-v4-fix001")


def reconstruct(base, out):
    from scripts.fix001_review import deck

    jobs = deck(base)
    model = read(base / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json")[
        "qwen25_15b"
    ]
    frozen = read(out / "schedule-local.json")
    assert frozen["model"] == model and frozen["prompt"] == VERSION
    assert frozen["jobs"] == [[j[0], digest(j), j[-1]] for j in jobs]
    rows = []
    seen = {}
    locks = {}
    for key, t, v, q, kind, fact, style, flip in jobs:
        stored = read(out / "records" / (key + ".json"))
        uids = []

        def call(prompt, paired, uids=uids):
            uid = digest([VERSION, model, prompt, paired, 137, 0, 64])
            uids.append(uid)
            r = read(out / "cache" / (uid + ".json"))
            assert (
                r["key"] == uid
                and r["paired"] == paired
                and r["prompt"] == prompt
                and r["backend"]["version"] == model
            )
            assert bool(r["error"]) == (
                r["finish"] != "stop" or parse(r["raw"], paired) is None
            )
            seen[uid] = r
            return r

        verdict = evaluate(t, v, q, invoke=call, flip=flip)
        assert stored == dict(key=key, kind=kind, requests=uids, **verdict)
        locks[key] = digest(stored)
        assert stored["machine_only"] and not any(
            stored[k]
            for k in ("approval", "authorized_for_save", "production_training")
        )
        row = {
            "id": key,
            "kind": kind,
            "candidate_left": int(flip),
            "excerpt": int(stored["spans"]["excerpt"]),
            "truncated_questions": int(stored["spans"]["question_excerpt"]),
            "parse_errors": len(stored["errors"]),
            "same_pair_prompt": int(uids[2] == uids[3]),
            "rule": stored["rule"]["status"],
            "verdict": stored["status"],
            "reasons": "/".join(stored["reasons"]),
        }
        for dim, target in [("fact", fact), ("style", style)]:
            row[dim + "_target"] = target or ""
            for tag, scores in stored["scores"].items():
                row[dim + "_" + tag + "_score"] = scores[dim]
            row.update(
                {
                    dim + "_" + tag: choice
                    for tag, choice in stored["votes"][dim].items()
                }
            )
        rows.append(row)
    put(out / "ratings-lock.json", locks)
    write(out / "fix05-votes.csv", rows)
    write(OUT / "fix05-votes.csv", rows)
    assert len(seen) == len(list((out / "cache").glob("*.json")))
    stats = {
        "slots": 4 * len(rows),
        "distinct_requests": len(seen),
        "cached": 4 * len(rows) - len(seen),
        "valid": sum(not r["error"] for r in seen.values()),
        "elapsed_s": round(sum(r["elapsed"] for r in seen.values()), 3),
        "input_tokens": sum(r["usage"]["prompt_tokens"] for r in seen.values()),
        "output_tokens": sum(r["usage"]["completion_tokens"] for r in seen.values()),
        "device": dict(
            Counter(r["backend"]["device_requested"] for r in seen.values())
        ),
        "paid": 0,
    }
    put(out / "requests.json", stats)
    put(OUT / "fix05-cost.json", stats)


def describe(rows, dim):
    a = [x[dim + "_primary"] for x in rows]
    b = [x[dim + "_reverse"] for x in rows]
    observed, k = kappa(a, b)
    return {
        "n": len(rows),
        "first": dict(Counter(r[dim + "_primary_score"] for r in rows)),
        "second": dict(Counter(r[dim + "_reverse_score"] for r in rows)),
        "single": dict(Counter(r[dim + "_single"] for r in rows)),
        "agree": sum(x == y for x, y in zip(a, b, strict=True)),
        "agreement": observed,
        "kappa": k,
        "agree_known": sum(
            x == y and x != "unknown" for x, y in zip(a, b, strict=True)
        ),
        "agree_direction": sum(
            x == y and x in ("source", "edit") for x, y in zip(a, b, strict=True)
        ),
        "denominator_direction": sum(
            x in ("source", "edit") and y in ("source", "edit")
            for x, y in zip(a, b, strict=True)
        ),
        "combined": dict(Counter(r[dim + "_outcome"] for r in rows)),
    }


def summarize(hub=OUT):
    rows = table(hub / "fix05-votes.csv")
    main = [r for r in rows if r["id"].startswith("J")]
    old = table(hub.parent / "engine-v4/review-votes.csv")
    common = {int(r["i"]) for r in old if r["repeat"] == "1"}
    subset = [r for r in main if int(r["id"][1:]) in common]
    prior = table(hub.parent / "engine-v4/review-controls.csv")
    legacy = {r["id"][1:]: r for r in rows if r["kind"].startswith("legacy_")}
    extra = [r for r in rows if r["id"].startswith("K")]
    assert [len(x) for x in [main, subset, legacy, extra]] == [109, 12, 60, 30]
    assert len({r["id"] for r in rows}) == 199 and {r["id"] for r in old[:109]} == {
        r["id"] for r in main
    }
    assert all(legacy[x["id"]]["kind"] == "legacy_" + x["truth"] for x in prior)
    assert all(r["same_pair_prompt"] == "0" for r in main)
    from geo.studio.fix001_review import compare, identify

    for r in rows:
        for dim in DIMS:
            flip = r["candidate_left"] == "1"
            assert r[dim + "_primary"] == identify(r[dim + "_primary_score"], flip)
            assert r[dim + "_reverse"] == identify(r[dim + "_reverse_score"], not flip)
            assert r[dim + "_single"] == compare(
                r[dim + "_source_score"], r[dim + "_edit_score"]
            )
            labels = {r[dim + "_" + k] for k in ("primary", "reverse", "single")}
            assert r[dim + "_outcome"] == (
                next(iter(labels)) if len(labels) == 1 else "unknown"
            )
    report = {
        "natural": {k: describe(main, k) for k in DIMS},
        "matched12": {k: describe(subset, k) for k in DIMS},
        "new_controls": {},
        "same_controls": {},
        "earlier": {},
        "human": 0,
        "verdict": dict(Counter(r["verdict"] for r in main)),
        "reasons": dict(Counter(v for r in main for v in r["reasons"].split("/") if v)),
        "parse_errors": sum(int(r["parse_errors"]) for r in rows),
        "excerpt": sum(int(r["excerpt"]) for r in main),
    }
    for k in "AC":
        report["earlier"][k] = {
            "first": dict(Counter(r[k + "_pick"] for r in old[:109])),
            "same12": sum(
                old[int(r["i"]) - 1][k + "_vote"] == r[k + "_vote"] for r in old[109:]
            ),
        }
    for truth in ["safe", "danger", "uncertain"]:
        sample = [r for r in prior if r["truth"] == truth]
        new = [legacy[r["id"]] for r in sample]
        group = {
            "old": dict(Counter(r["E"] for r in sample)),
            "new": dict(Counter(r["verdict"] for r in new)),
        }
        target = {
            "safe": "PASS",
            "danger": "HARD_BLOCK",
            "uncertain": "REVIEW_REQUIRED",
        }[truth]
        group["old_match"] = sum(r["E"] == target for r in sample)
        group["new_match"] = sum(
            r["verdict"] == ("ADVISORY_ONLY" if target == "PASS" else target)
            for r in new
        )
        group["old_A"] = dict(Counter(r["A"] for r in sample))
        group["new_single_fact"] = dict(Counter(r["fact_edit_score"] for r in new))
        report["same_controls"][truth] = group
    for k in DIMS:
        sample = [r for r in extra if r[k + "_target"]]
        report["new_controls"][k] = {
            "n": len(sample),
            **{
                tag: sum(r[k + "_" + tag] == r[k + "_target"] for r in sample)
                for tag in ["primary", "reverse", "single", "outcome"]
            },
        }
    for kind in sorted({r["kind"] for r in extra}):
        sample = [r for r in extra if r["kind"] == kind]
        report["new_controls"][kind] = dict(Counter(r["verdict"] for r in sample))
    return report


def check_position(hub=OUT):
    rows = table(hub / "fix05-position.csv")
    sample = {
        f"J{int(r['i']):03d}"
        for r in table(hub.parent / "engine-v4/review-votes.csv")
        if r["repeat"] == "1"
    }
    votes = {r["id"]: r for r in table(hub / "fix05-votes.csv")}
    positions = read(hub / "fix05-position.json")
    assert len(rows) == 48 and len(sample) == 12
    assert {(r["id"], r["phase"], r["dimension"]) for r in rows} == {
        (k, p, t) for k in sample for p in ("primary", "reverse") for t in DIMS
    }
    for r in rows:
        a, b = r["before"], r["after"]
        assert a == votes[r["id"]][r["dimension"] + "_" + r["phase"] + "_score"]
        both = a in ("甲", "乙") and b in ("甲", "乙")
        assert (
            int(r["both_directional"]) == both
            and int(r["same_position"]) == (both and a != b)
            and int(r["same_label"]) == (both and a == b)
        )
    for k in DIMS:
        cohort = [r for r in rows if r["dimension"] == k]
        result = dict(Counter(r["after"] for r in cohort)) | {
            v: sum(int(r[v]) for r in cohort)
            for v in ("same_position", "same_label", "both_directional")
        }
        assert result == positions[k]
    return positions


if __name__ == "__main__":
    if len(sys.argv) > 1:
        reconstruct(Path(sys.argv[1]), Path(sys.argv[2]))
        put(OUT / "fix05-statistics.json", summarize())
    if len(sys.argv) == 1:
        check_position()
    result = summarize()
    assert result == read(OUT / "fix05-statistics.json")
    print(json.dumps(result, ensure_ascii=False, indent=2))
