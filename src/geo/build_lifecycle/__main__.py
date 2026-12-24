"""CLI for scoped risk replay and a reproducible synthetic drift benchmark."""

import argparse
import json
from pathlib import Path

from . import apply_event, profiles, replay
from .drift import benchmark


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--trials", type=int, default=60)
    args = cli.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)

    def write(name, data):
        (args.out / name).write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    rows = profiles("synthetic", at="2026-01-01T00:00:00Z")
    write("profiles.json", rows)
    p = apply_event(
        rows[0],
        {
            "type": "scan",
            "at": "2026-01-02T00:00:00Z",
            "fact_risk": True,
            "error_counts": [[1, 100], [18, 100]],
        },
    )
    p = apply_event(
        p,
        {
            "type": "review",
            "at": "2026-01-02T01:00:00Z",
            "actor": "synthetic-reviewer",
            "reason": "合成风险复核",
            "ticket_id": p["tickets"][0]["id"],
            "decision": "accept",
        },
    )
    if replay(rows[0], p["history"]) != p:
        raise ValueError("Replay failed")
    write("synthetic_review.json", p)
    write("synthetic_drift.json", benchmark(trials=args.trials))


if __name__ == "__main__":
    main()
