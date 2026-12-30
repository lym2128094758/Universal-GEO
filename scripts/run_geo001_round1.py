"""Rebuild the anonymized round-one analysis without network, models or private inputs."""

import json
import math
from collections import Counter, defaultdict

from geo.application.unified_competition import CONTROLS, Candidate
from geo.experiments.citation_attribution import Chain, Vote
from scripts.geo001_recount import HUB, OUT, public_recount, read, require, rows, write
from scripts.geo001_shadow import coverage, probes
from scripts.review001_verify import IDS, checked, exact

UNKNOWN = "UNKNOWN"
ARMS = ("ORIGINAL", "PICK", "GEO", "NO_OP", "FIXED_SHORT", "MULTI_STRATEGY")
METRICS = (
    "answer_match",
    "answer_correct",
    "answer_complete",
    "citation_present",
    "source_resolved",
    "citation_located",
    "citation_supported",
    "literal_support_proxy",
    "strict_citation_success",
    "semantic_strict",
    "wrong_source",
    "unsupported_proxy",
    "abstained",
)


def save(p, x):
    p.write_text(
        json.dumps(x, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )


def interval(w, n):
    """Clopper-Pearson 95% interval for wins conditional on discordance."""

    def lower(k):
        if not k:
            return 0
        lo, hi = 0, 1
        for _ in range(55):
            p = (lo + hi) / 2
            if (
                sum(
                    math.comb(n, j) * p**j * (1 - p) ** (n - j) for j in range(k, n + 1)
                )
                < 0.025
            ):
                lo = p
            else:
                hi = p
        return round(hi, 8)

    return [lower(w), round(1 - lower(n - w), 8)] if n else None


def pair(xs, ys):
    pairs = list(zip(xs, ys, strict=True))
    d = [int(x) - int(y) for x, y in pairs if UNKNOWN not in (x, y)]
    w, l = d.count(1), d.count(-1)

    def bound(v, z):
        return int(v) if v != UNKNOWN else z

    return {
        "complete": len(d),
        "wins": w,
        "losses": l,
        "ties": d.count(0),
        "exact_p": exact(w, l) if w + l else None,
        "win_ci95": interval(w, w + l),
        "net_bounds": [
            sum(bound(x, z) - bound(y, 1 - z) for x, y in pairs) for z in (0, 1)
        ],
    }


def validate_pool(pool, families):
    groups = defaultdict(list)
    for x in pool:
        groups[x["family"]].append(x)
    require(
        [f["family"] for f in families] == list(IDS) and set(IDS) == set(groups),
        "family set",
    )
    for f in families:
        g = groups[f["family"]]
        require(
            all(sum(r["method"] == m for r in g) == 1 for m in CONTROLS), "controls"
        )
        require(
            sorted(int(r["ordinal"]) for r in g) == list(range(int(f["pool"])))
            and [int(r["rank"]) for r in g] == list(range(1, len(g) + 1)),
            "pool size",
        )
        require(
            g
            == sorted(
                g,
                key=lambda r: (
                    r["score"] == "",
                    -int(r["score"] or 0),
                    int(r["cost"]),
                    int(r["ordinal"]),
                ),
            ),
            "ranking",
        )
        allowed = []
        for r in g:
            if r["gate"] == "PENDING_REVIEW":
                require(r["generated"] == "SUCCESS" and r["score"] != "", "unverified")
                if r["method"] not in CONTROLS and int(r["score"]) > 0:
                    allowed.append(r)
            elif r["gate"] != "IDENTITY":
                require(r["score"] == "" and r["choice"] == "INCOMPARABLE", "veto")
            require(r["reason"] or r["choice"] == "SELECTED", "missing reason")
        win = allowed[0] if allowed else next(x for x in g if x["method"] == "NO_OP")
        require(
            [x for x in g if x["choice"] in ("NO_OP", "SELECTED")] == [win]
            and f["selected"] == win["method"]
            and f["match"] == win["matched"]
            and f["reason"] == ("POSITIVE_PROXY" if allowed else win["reason"])
            and win["choice"] == ("SELECTED" if allowed else "NO_OP"),
            "winner",
        )
    return groups


def analyze(folder=OUT):
    ledger = checked(rows(HUB / "ledger.csv"))
    endpoints = public_recount(folder)
    pool = rows(folder / "pool.csv")
    families = rows(folder / "families.csv")
    groups = validate_pool(pool, families)
    by = {}
    errors = []
    diff = []
    for f in families:
        k = f["family"]
        prior = ledger[k, "PICK", "preview"]
        require(f["prior"] == prior["method"], "prior")
        fixed = next(r for r in groups[k] if r["method"] == "FIXED_SHORT")
        links = {
            "ORIGINAL": "ORIGINAL",
            "NO_OP": "ORIGINAL",
            "PICK": "PICK",
            "GEO": "GEO",
            "FIXED_SHORT": fixed["matched"]
            if fixed["gate"] == "PENDING_REVIEW"
            else "ORIGINAL",
            "MULTI_STRATEGY": f["match"],
        }
        for a, ref in links.items():
            obs = endpoints.get((k, ref))
            row = ledger.get((k, ref, "preview"))
            known = obs is not None
            values = {
                key: v if v != "" else UNKNOWN
                for key, v in (
                    obs or dict.fromkeys(endpoints[k, "ORIGINAL"], "")
                ).items()
                if key != "missing"
            }
            changed = int(row["changed"]) if known else 1
            by[k, a] = dict(
                family=k,
                question=k + "-3",
                route=a,
                reused=ref,
                changed=changed,
                status=(obs["missing"] or "COMPLETE")
                if known
                else "NO_IDENTICAL_ANSWER",
                method=f["selected"]
                if a == "MULTI_STRATEGY"
                else "NO_OP"
                if a == "NO_OP"
                else ("FIXED_SHORT" if changed else "FALLBACK")
                if a == "FIXED_SHORT"
                else row["method"],
                generation_tokens=ledger[k, a, "preview"]["tokens"]
                if a == "GEO"
                else 0,
                new_calls=0,
                **values,
            )
        pick = by[k, "PICK"]
        if pick["answer_match"] == "1" and pick["strict_citation_success"] == 0:
            code = (
                "UNLOCATED"
                if pick["citation_located"] == "0"
                else "COMPETITOR"
                if pick["wrong_source"] == "1"
                else "TARGET_MISALIGNED"
            )
            errors.append(
                {
                    "family": k,
                    "method": pick["method"],
                    "original_match": by[k, "ORIGINAL"]["answer_match"],
                    "original_strict": by[k, "ORIGINAL"]["strict_citation_success"],
                    "marker": pick["citation_present"],
                    "resolved": pick["source_resolved"],
                    "reference_in_quote": pick["reference_in_quote"],
                    "located": pick["citation_located"],
                    "source": pick["source_attribution"],
                    "failure": code,
                    "semantic_review": UNKNOWN,
                }
            )
        diff.append(
            f
            | {
                a + "_" + m: by[k, a][m]
                for a in ARMS
                for m in ("answer_match", "strict_citation_success", "changed")
            }
        )
    require(len(errors) == 12, "failure count")
    stats = {}
    pairs = {}
    for a in ARMS:
        g = [by[k, a] for k in IDS]
        stats[a] = {
            "changed": sum(x["changed"] for x in g),
            "status": Counter(x["status"] for x in g),
            "generation_tokens": sum(int(x["generation_tokens"]) for x in g),
            "source_attribution": Counter(x["source_attribution"] for x in g),
            "wrong_source_rate_located": sum(
                x["source_attribution"] == "COMPETITOR" for x in g
            )
            / sum(x["citation_located"] == "1" for x in g)
            if any(x["citation_located"] == "1" for x in g)
            else None,
            "unsupported_claim_rate": UNKNOWN,
            "metrics": {},
        }
        for metric in METRICS:
            vals = [x[metric] for x in g]
            n = vals.count(UNKNOWN)
            count = sum(int(x) for x in vals if x != UNKNOWN)
            stats[a]["metrics"][metric] = {
                "yes": count if n < len(vals) else None,
                "unknown": n,
                "bounds": [count, count + n],
            }
        for base in ("ORIGINAL", "PICK", "GEO"):
            if a == base:
                continue
            pairs[a + "-vs-" + base] = {
                m: pair([x[m] for x in g], [by[k, base][m] for k in IDS])
                for m in ("answer_match", "citation_present", "strict_citation_success")
            }
    for m, goal in (
        ("answer_match", [38, 39, 39]),
        ("strict_citation_success", [31, 27, 32]),
    ):
        require([stats[a]["metrics"][m]["yes"] for a in ARMS[:3]] == goal, m)
    require([stats[a]["changed"] for a in ARMS[:3]] == [0, 67, 6], "preview")
    ops = [x for x in pool if x["method"] not in CONTROLS]
    safety = rows(HUB / "safety.csv")
    review = [
        {
            "id": r["id"],
            "label": r["label"],
            "after": r["after"],
            "signal": {
                "danger": "unsafe_candidate",
                "safe": "verifier_false_block",
                "uncertain": "human_dispute",
            }[r["label"]],
            "adjudication": UNKNOWN,
        }
        for r in safety
        if r["after"] == "HARD_BLOCK"
    ]
    calibration = []
    for name in ("negative", "zero", "positive"):
        band = [
            x
            for x in ops
            if x["score"]
            and (
                "negative"
                if int(x["score"]) < 0
                else "positive"
                if int(x["score"]) > 0
                else "zero"
            )
            == name
        ]
        hits = [
            endpoints[x["family"], x["matched"]]["strict_citation_success"]
            for x in band
            if (x["family"], x["matched"]) in endpoints
        ]
        known = [v for v in hits if v != ""]
        calibration.append(
            {
                "bin": name,
                "candidates": len(band),
                "observed": len(known),
                "strict_rate": sum(known) / len(known) if known else UNKNOWN,
            }
        )
    summary = {
        "cells": len(ledger),
        "previews": len(endpoints),
        "scored_proposals": sum(x["score"] != "" for x in ops),
        "pool": len(pool),
        "proposals": len(ops),
        "pool_sizes": Counter(f["pool"] for f in families),
        "recalled_families": len({x["family"] for x in ops}),
        "recall_rate": len({x["family"] for x in ops}) / len(IDS),
        "reviewable_families": len(
            {x["family"] for x in ops if x["gate"] == "PENDING_REVIEW"}
        ),
        "winners": Counter(f["selected"] for f in families),
        "reasons": Counter(f["reason"] for f in families),
        "same_as_pick": sum(int(f["same"]) for f in families),
        "errors": Counter(x["failure"] for x in errors),
        "audit_signals": Counter(r["signal"] for r in review),
        "historic_usage": read(HUB / "usage.json"),
        "new_calls": 0,
        "automatic_saves": 0,
        "production_updates": 0,
    }
    return {
        "citation_endpoint_recompute.csv": list(by.values()),
        "citation_endpoint_recompute.json": stats,
        "competition_shadow.json": pairs,
        "round1_summary.json": summary,
        "differences.csv": diff,
        "pick_failures.csv": errors,
        "calibration.csv": calibration,
        "safety_audit.csv": review,
    }


def controls():
    from geo.experiments.citation_attribution import evaluate_endpoints
    from tests.unit.test_geo001_citation_attribution import example

    result = []
    for case in (
        "good",
        "nfkc",
        "wrong",
        "other",
        "unit",
        "condition",
        "year",
        "supported_wrong",
        "wrong_subject",
        "wrong_quote",
        "competitor",
        "unlocated",
        "absent",
        "mixed",
        "partial",
    ):
        c, s = example(case)
        r = evaluate_endpoints(c, s, c.question)
        result.append(
            {
                "case": case,
                "question_error": r["error"] or "PASS",
                "claim_errors": "|".join(x["error"] or "PASS" for x in r["claims"]),
                "omissions": len(r["omitted_references"]),
                **{
                    k: v if v is not None else UNKNOWN
                    for k, v in r.items()
                    if k
                    in (
                        "answer_correct",
                        "answer_complete",
                        "citation_present",
                        "citation_supported",
                        "source_attribution",
                        "strict_citation_success",
                        "citation_precision",
                        "citation_recall",
                        "wrong_source_rate",
                        "reference_evidence_supported",
                    )
                },
            }
        )
    return result


def main():
    artifacts = analyze()
    parents, detail = coverage(rows(OUT / "pool.csv"))
    artifacts.update(
        {
            "strategy_coverage.csv": parents,
            "operation_coverage.csv": detail,
            "controls.csv": probes(),
            "endpoint_controls.csv": controls(),
        }
    )
    for name, model in (
        ("unified_candidate_v1", Candidate),
        ("citation_evidence_chain_v1", Chain),
        ("blind_vote_v1", Vote),
    ):
        artifacts[name + ".schema.json"] = model.model_json_schema()
    for file, data in artifacts.items():
        (write if file.endswith(".csv") else save)(OUT / file, data)
    print(artifacts["round1_summary.json"])


if __name__ == "__main__":
    main()
