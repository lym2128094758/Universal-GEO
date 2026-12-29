"""Isolated monitoring and review replay, using the frozen lifecycle graph."""

import argparse
import csv
from collections import Counter
from pathlib import Path
from statistics import mean

import numpy as np

from geo.domain.state_machines import (
    TRANSITIONS,
    S,
    TransitionEvidence,
    validate_transition,
)
from scripts.bt2_rank_audit import save, write


def detectors(values, baseline=0.5, batch=20):
    # Each observation is a batch response rate. Both directions are monitored.
    alarms = {
        k: []
        for k in (
            "EWMA",
            "sliding_window",
            "simple_threshold",
            "CUSUM",
            "hierarchical_beta",
        )
    }
    z = baseline
    up = down = 0.0
    for i, x in enumerate(values):
        z = 0.25 * x + 0.75 * z
        window = values[max(0, i - 4) : i + 1]
        up = max(0, up + x - baseline - 0.06)
        down = max(0, down + baseline - x - 0.06)
        # Global beta prior -> platform baseline -> five-batch strategy posterior.
        pooled = (1 + baseline * 100) / 102
        post = (pooled * 30 + sum(window) * batch) / (30 + len(window) * batch)
        sd = (post * (1 - post) / (31 + len(window) * batch)) ** 0.5
        flags = {
            "EWMA": abs(z - baseline) >= 0.13,
            "sliding_window": len(window) == 5 and abs(mean(window) - baseline) >= 0.15,
            "simple_threshold": abs(x - baseline) >= 0.30,
            "CUSUM": max(up, down) >= 0.50,
            "hierarchical_beta": abs(post - baseline) > 3 * sd,
        }
        for key, flag in flags.items():
            if flag:
                alarms[key].append(i)
        if flags["CUSUM"]:
            up = down = 0.0
    return alarms


def simulate(repeats=120):
    scenarios = {
        "reversal": [0.65] * 20 + [0.35] * 30 + [0.65] * 30,
        "gradual": [0.50] * 20
        + [0.5 - 0.01 * (i + 1) for i in range(30)]
        + [0.50] * 30,
        "stable": [0.50] * 80,
    }
    ledger = []
    for rep in range(repeats):
        for name, rates in scenarios.items():
            rng = np.random.default_rng(4100400 + rep)
            values = (rng.binomial(20, rates) / 20).tolist()
            for method, points in detectors(values, baseline=rates[0]).items():
                before = 80 if name == "stable" else 20
                first = (
                    next((i - 20 for i in points if 20 <= i < 50), None)
                    if name != "stable"
                    else None
                )
                recovery = (
                    next(
                        (
                            i - 50
                            for i in range(50, 78)
                            if not set(range(i, i + 3)).intersection(points)
                        ),
                        None,
                    )
                    if first is not None
                    else None
                )
                ledger.append(
                    {
                        "replicate": rep,
                        "scenario": name,
                        "method": method,
                        "false_alarm": int(any(i < before for i in points)),
                        "delay": first,
                        "recovery": recovery,
                        "switches": sum(
                            (i in points) != ((i - 1) in points)
                            for i in range(1, len(values))
                        ),
                        "alarms": len(points),
                    }
                )
    summary = []
    for method in sorted({r["method"] for r in ledger}):
        for scenario in scenarios:
            rows = [
                r for r in ledger if r["method"] == method and r["scenario"] == scenario
            ]
            detected = [r["delay"] for r in rows if r["delay"] is not None]
            recovered = [r["recovery"] for r in rows if r["recovery"] is not None]
            summary.append(
                {
                    "method": method,
                    "scenario": scenario,
                    "n": len(rows),
                    "false_alarm_rate": mean(r["false_alarm"] for r in rows),
                    "detected": len(detected) if scenario != "stable" else None,
                    "mean_delay": mean(detected) if detected else None,
                    "recovered": len(recovered) if scenario != "stable" else None,
                    "mean_recovery": mean(recovered) if recovered else None,
                    "mean_switches": mean(r["switches"] for r in rows),
                }
            )
    return ledger, summary


def review(
    *, scope, age_days, ttl, observed_version, expected_version, gains, incidents, alarm
):
    if not scope or ttl <= 0 or age_days < 0 or incidents < 0 or not gains:
        raise ValueError("missing shadow evidence")
    reasons = [
        name
        for name, flag in (
            ("ttl", age_days >= ttl),
            ("version", observed_version != expected_version),
            ("safety", incidents > 0),
            ("drift", alarm),
            ("negative_feedback", mean(gains) < 0),
        )
        if flag
    ]
    return {
        "scope": scope,
        "age_days": age_days,
        "ttl_days": ttl,
        "observed_version": observed_version,
        "expected_version": expected_version,
        "runs": len(gains),
        "distribution": dict(Counter(gains)),
        "negative": sum(x < 0 for x in gains),
        "incidents": incidents,
        "reasons": reasons,
        "pause_recommended": bool(reasons),
        "review_required": bool(reasons),
        "production_update": False,
    }


def reactivation(evidence: TransitionEvidence):
    # Validate the documented human approval and re-verification requirements, with no write.
    return validate_transition(
        S.S11_REVERIFY_OR_REVISE, S.S7_CONDITIONAL_CANARY, evidence
    )


def rollback(history, index, actor):
    if not actor or index < 0 or index >= len(history) - 1:
        raise ValueError("reviewer and existing previous model required")
    return {
        "from_model": history[-1][0],
        "to_model": history[index][0],
        "old_weight": history[-1][1],
        "restored_weight": history[index][1],
        "actor": actor,
        "production_update": False,
    }


def run(source: Path, out: Path):
    with (source / "gain-observations.csv").open(encoding="utf-8-sig") as f:
        rows = [
            r for r in csv.DictReader(f) if r["role"] == "0" and r["eligible"] == "1"
        ]
    base = {r["family"]: int(r["adopted"]) for r in rows if r["edit"] == "0"}
    ledger, summary = simulate()
    reports = []
    for op in ("seam", "bind_block", "E06"):
        gains = [
            int(r["adopted"]) - base[r["family"]] for r in rows if r["operation"] == op
        ]
        reports.append(
            {
                "operation": op,
                "scope": "BT003 historical qualified first question",
                "runs": len(gains),
                "win": gains.count(1),
                "loss": gains.count(-1),
                "tie": gains.count(0),
                "production_update": False,
            }
        )
    mock = review(
        scope="simulation only",
        age_days=31,
        ttl=30,
        observed_version="v2",
        expected_version="v1",
        gains=[1, 0, -1, -1],
        incidents=1,
        alarm=bool(detectors([0.5] * 20 + [0.2] * 30)["CUSUM"]),
    )
    out.mkdir(parents=True, exist_ok=True)
    write(out / "gain-lifecycle.csv", reports)
    write(out / "gain-drift.csv", ledger)
    save(
        out / "gain-lifecycle-summary.json",
        {
            "production_update": False,
            "graph": {s.value: sorted(t.value for t in TRANSITIONS[s]) for s in S},
            "simulation_review": mock,
            "simulation_rollback": rollback(
                [("v1", 0.4), ("v2", 0.6)], 0, "simulated-reviewer"
            ),
            "scenarios": summary,
        },
    )
    return reports


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    print(run(args.source, args.output))
