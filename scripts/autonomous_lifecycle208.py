"""Fixed-seed shadow drift scenarios while preserving the frozen S0-S13 graph."""

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from statistics import fmean

from geo.build_lifecycle.drift import monitor
from scripts.run_pipeline099 import write

SCENARIOS = (
    "stable",
    "sudden",
    "gradual",
    "seasonal",
    "short_noise",
    "model_epoch",
    "industry_mix",
    "local_use_case",
    "authorization_revoke",
    "recovered",
)
WINDOWS = {
    "sudden": (20, 100),
    "gradual": (30, 100),
    "model_epoch": (20, 100),
    "local_use_case": (35, 80),
    "recovered": (20, 60),
}


def profile(name, index):
    if name in {"sudden", "model_epoch"}:
        return 1.4 if index >= 20 else 0
    if name == "gradual":
        return min(1.5, max(0, (index - 20) / 35))
    if name == "seasonal":
        return 0.6 * math.sin(index / 5)
    if name == "short_noise":
        return 2.0 if 32 <= index < 35 else 0
    if name in {"industry_mix", "local_use_case"}:
        return 0.9 if 35 <= index < 80 else 0
    if name == "recovered":
        return 1.4 if 20 <= index < 60 else 0
    return 0


def simulate(trials=40):
    rng = Random(9208)
    outcomes = defaultdict(list)
    for _ in range(trials):
        reference = [rng.gauss(0, 1) for _ in range(100)]
        sequence = [rng.gauss(0, 1) for _ in range(100)]
        for name in SCENARIOS:
            if name == "authorization_revoke":
                outcomes[(name, "AUTHORITY_SNAPSHOT_REQUIRED")].append(
                    {
                        "detection": False,
                        "false_alarm": False,
                        "observed_delay": None,
                        "episodes": 0,
                        "alert_points": 0,
                        "recovered": False,
                        "contract_check_at": 20,
                    }
                )
                continue
            for method, row in monitor(
                reference, [v + profile(name, i) for i, v in enumerate(sequence)]
            ).items():
                window = WINDOWS.get(name)
                events = row["alerts"]
                on = [i for i in events if window and window[0] < i <= window[1]]
                episodes = sum(
                    i == 0 or index > events[i - 1] + 1
                    for i, index in enumerate(events)
                )
                outcomes[(name, method)].append(
                    {
                        "detection": bool(on),
                        "false_alarm": any(
                            not window or i <= window[0] for i in events
                        ),
                        "observed_delay": on[0] - window[0] - 1 if on else None,
                        "episodes": episodes,
                        "alert_points": len(events),
                        "recovered": row["recovered"],
                    }
                )
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--aggregate", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    records = simulate()
    summaries = []
    for (scenario, method), rows in sorted(records.items()):
        observed = [r["observed_delay"] for r in rows if r["detection"]]
        summaries.append(
            {
                "scenario": scenario,
                "method": method,
                "trials": len(rows),
                "synthetic_shift_detection_rate": sum(r["detection"] for r in rows)
                / len(rows)
                if scenario in WINDOWS
                else None,
                "early_or_unlabeled_alert_rate": sum(r["false_alarm"] for r in rows)
                / len(rows)
                if scenario != "authorization_revoke"
                else None,
                "mean_detected_delay": fmean(observed) if observed else None,
                "alert_episode_count_total": sum(r["episodes"] for r in rows),
                "shadow_pause_proxy_observations_total": sum(
                    r["alert_points"] for r in rows
                ),
                "recovered_after_injected_shift": sum(
                    r["recovered"] and r["detection"] for r in rows
                )
                if scenario == "recovered"
                else None,
            }
        )
    outcome = {
        "profiles": list(SCENARIOS),
        "provenance": "SYNTHETIC_ENGINEERING_ONLY",
        "profile_event_rows": len(summaries),
        "configured_production_changes": 0,
        "observed_real_platform_drift": None,
        "authority_revocation": "handled by authority snapshot; no score-based detection",
        "method_scenario_counts": dict(Counter(row["method"] for row in summaries)),
        "rows": summaries,
    }
    write(args.out / "aggregate.json", outcome)
    if args.aggregate:
        write(args.aggregate, outcome)
    print(json.dumps({k: v for k, v in outcome.items() if k != "rows"}))


if __name__ == "__main__":
    main()
