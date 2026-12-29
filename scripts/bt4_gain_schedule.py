"""Tier 0–2 read-only replay with checkpointing and explicit closed Tier 3."""

import csv
import hashlib
import json
from pathlib import Path
from time import perf_counter

from scripts.bt2_rank_audit import save, write


def cached(folder, version, tier, key, job, retries=2):
    if tier not in (0, 1, 2):
        raise ValueError("only local historical tiers are allowed")
    ref = hashlib.sha256(json.dumps([version, tier, key]).encode()).hexdigest()
    path = folder / (ref + ".json")
    if path.is_file():
        record = json.loads(path.read_bytes())
        if (
            record["ref"] != ref
            or record["checksum"]
            != hashlib.sha256(
                json.dumps(record["result"], sort_keys=True).encode()
            ).hexdigest()
        ):
            raise ValueError("checkpoint mismatch")
        return record["result"], 0
    for attempt in range(1, retries + 2):
        try:
            value = job()
            temp = path.with_suffix(".partial")
            save(
                temp,
                {
                    "ref": ref,
                    "checksum": hashlib.sha256(
                        json.dumps(value, sort_keys=True).encode()
                    ).hexdigest(),
                    "result": value,
                },
            )
            temp.replace(path)
            return value, attempt
        except (OSError, TimeoutError):
            if attempt > retries:
                raise
    raise ValueError("invalid retry count")


def replay(source: Path, out: Path):
    source = source / "gain-observations.csv"
    version = "bt4-gain-replay-1/" + hashlib.sha256(source.read_bytes()).hexdigest()
    with source.open(encoding="utf-8-sig") as f:
        groups = {}
        for r in csv.DictReader(f):
            groups.setdefault(r["request"], []).append(r)
    folder = out / "local-request-cache"
    folder.mkdir(exist_ok=True)
    with (out / "gain-draw.csv").open(encoding="utf-8-sig") as f:
        draw = list(csv.DictReader(f))
    results = []
    for row in draw:
        records = groups[row["request"]]
        r = records[0]
        for tier in range(3):

            def work(tier=tier, r=r, records=records):
                if tier == 0:
                    return [
                        {
                            k: item[k]
                            for k in (
                                "family",
                                "id",
                                "role",
                                "eligible",
                                "paragraphs",
                                "length",
                                "cost",
                            )
                        }
                        for item in records
                    ]
                if tier == 1:
                    return {
                        k: r[k]
                        for k in (
                            "top_target",
                            "packed_target",
                            "joint",
                            "competitors",
                            "budget_used",
                        )
                    }
                strict = int(all(int(r[k]) for k in ("target", "supported", "fact")))
                if str(strict) != r["adopted"]:
                    raise ValueError("strict citation mismatch")
                return {"strict": strict, "correct": int(r["correct"])}

            start = perf_counter()
            result, attempts = cached(folder, version, tier, row["request"], work)
            if tier == 2 and str(result["strict"]) != row["y"]:
                raise ValueError("sample outcome mismatch")
            results.append(
                {k: row[k] for k in ("method", "budget", "request", "pi")}
                | {
                    "tier": tier,
                    "cache_hit": int(not attempts),
                    "attempts": attempts,
                    "seconds": perf_counter() - start,
                    "external_calls": 0,
                }
            )
    write(out / "local-replay.csv", results)
    return {
        "positions": len(results),
        "unique_requests": len({x["request"] for x in results}),
        "hits": sum(x["cache_hit"] for x in results),
        "seconds": sum(x["seconds"] for x in results),
        "external_calls": 0,
    }


if __name__ == "__main__":
    import sys

    print(json.dumps(replay(Path(sys.argv[1]), Path(sys.argv[2]))))
