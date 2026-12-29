"""BT004 mismatch and unique model-request receipts, read only."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from geo.build_strategy import fingerprint
from scripts.bt2_rank_audit import save, write


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def mismatch(source):
    rows = read(source / "gain-observations.csv")
    base = {(r["family"], r["role"]): r for r in rows if r["edit"] == "0"}
    counts = Counter()
    for r in rows:
        if r["eligible"] != "1" or r["edit"] != "1":
            continue
        a = base[r["family"], r["role"]]
        d = int(r["adopted"]) - int(a["adopted"])
        proxy = float(r["visible_mean"]) - float(a["visible_mean"])
        direction = int(proxy > 1e-9) - int(proxy < -1e-9)
        counts["pairs"] += 1
        counts[{-1: "loss", 0: "tie", 1: "win"}[d]] += 1
        if d:
            counts["changed"] += 1
            counts[{-1: "opposite", 0: "proxy_ties", 1: "same"}[direction * d]] += 1
    return dict(counts)


def classify(record):
    try:
        parsed = json.loads(record["raw"])
        schema = isinstance(parsed, dict) and all(
            isinstance(parsed.get(k), str) for k in ("answer", "source", "quote")
        )
    except (ValueError, TypeError):
        parsed = None
        schema = False
    if (
        record["finish"] == "length"
        and record["usage"]["completion_tokens"] == record["limit"]
    ):
        return "OUTPUT_TOKEN_LIMIT", schema
    if record["finish"] != "stop":
        return "NON_STOP", schema
    if parsed is None:
        return "JSON_INVALID", False
    if not schema:
        return "FORMAT_INVALID", False
    return "COMPLETE", True


def audit(old, out):
    folder = next(old.glob("22_*/tier2"))
    jobs = json.loads((folder / "assignments.json").read_bytes())
    version = json.loads((folder / "settings.json").read_bytes())["model"]
    grid = read(folder.parent / "tier2.csv")
    requests = defaultdict(list)
    for job, r in zip(jobs, grid, strict=True):
        if (
            any(
                str(job[k]) != r[k]
                for k in ("id", "query", "arm", "phase", "used", "arm_status")
            )
            or fingerprint(job["prompt"]) != job["request"]
        ):
            raise ValueError("assignment mismatch")
        requests[r["request"]].append((job, r))
    ledger = []
    for key, items in requests.items():
        job, r = items[0]
        if any(
            a["request"] != job["request"]
            or b["status"] != r["status"]
            or b["strict"] != r["strict"]
            for a, b in items
        ):
            raise ValueError("aliased request conflict")
        filekey = fingerprint(
            json.dumps(
                [version, "answer", job["prompt"], 180, 137, 0], ensure_ascii=False
            )
        )
        receipt = json.loads((folder / (job["request"] + ".json")).read_bytes())
        cached = json.loads((folder / "cache" / (filekey + ".json")).read_bytes())
        if (
            cached["key"] != filekey
            or cached["prompt"] != job["prompt"]
            or cached["model_version"] != version
            or cached["finish"] != receipt["finish"]
            or receipt["status"] != r["status"]
        ):
            raise ValueError("receipt mismatch")
        reason, schema = classify(cached)
        valid = reason == "COMPLETE"
        if valid != (r["status"] == "complete") or (
            not valid and any(r[k] for k in ("A", "V", "strict"))
        ):
            raise ValueError("invalid result became label")
        output = receipt.get("output")
        if valid and output != json.loads(cached["raw"]):
            raise ValueError("parsed output mismatch")
        ledger.append(
            {
                "request": key,
                "aliases": len(items),
                "finish": cached["finish"],
                "input_tokens": cached["usage"]["prompt_tokens"],
                "output_tokens": cached["usage"]["completion_tokens"],
                "limit": cached["limit"],
                "valid": int(valid),
                "schema_valid": int(schema),
                "reason": reason,
                "empty_abstention": int(
                    not any(output[k].strip() for k in ("answer", "source", "quote"))
                )
                if valid
                else None,
                "A": r["A"],
                "V": r["V"],
                "strict": r["strict"],
            }
        )
    if len({job["request"] for job in jobs}) != len(ledger):
        raise ValueError("duplicate public request ID")
    n = sum(r["valid"] for r in ledger)
    wins = sum(int(r["strict"]) for r in ledger if r["valid"])
    total = len(ledger)
    summary = {
        "requests": total,
        "raw_rows": len(grid),
        "valid_requests": n,
        "invalid_requests": total - n,
        "reason_counts": dict(Counter(r["reason"] for r in ledger)),
        "strict_observed": wins,
        "complete_case_rate": wins / n if n else None,
        "conservative_rate": wins / total,
        "optimistic_bound": (wins + total - n) / total,
        "max_prompt_tokens": max(r["input_tokens"] for r in ledger),
        "cache_keys_verified": total,
    }
    write(out / "env-invalid-requests.csv", ledger)
    save(out / "env-invalid-summary.json", summary)
    save(
        out / "env-mismatch-summary.json",
        mismatch(Path("research/review/core-breakthrough003")),
    )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("bt004", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    print(audit(args.bt004, args.output))
