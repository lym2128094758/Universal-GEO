"""Run prolonged Studio queue acceptance in a throwaway local database."""

import argparse
import json
from pathlib import Path

from geo.studio.store import Store
from scripts.run_pipeline099 import offline_database
from scripts.soak22 import exercise


def observe(duration):
    with offline_database() as db:
        result = exercise(db, duration)
        timing = Store(db).rows("""SELECT count(*) AS n,
            percentile_cont(0.50) WITHIN GROUP (ORDER BY latency_ms) AS p50_ms,
            percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_ms,
            max(latency_ms) AS max_ms
            FROM (
              SELECT extract(epoch FROM (updated-created)) * 1000 AS latency_ms
              FROM geo_studio.jobs WHERE kind='diagnosis' AND status='done'
            ) duration""")[0]
        if not (
            result["completed"] == result["sent"] == timing["n"]
            and timing["n"] > 0
            and result["stopped"]
            and not (result["pending"] or result["failed"] or result["pool_remaining"])
            and len(result["disconnect_injection_s"]) == (2 if duration >= 30 else 1)
        ):
            raise ValueError("isolated workload did not drain safely")
    return result | {
        "queue_to_done_latency_ms": {
            key: (float(value) if key != "n" else value)
            for key, value in timing.items()
        }
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--duration", type=float, default=180)
    args = cli.parse_args()
    result = observe(args.duration)
    with args.output.open("x", encoding="utf8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
