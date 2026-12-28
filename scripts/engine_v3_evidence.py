"""Layered offline evidence and observation contract. Business values default to unknown."""

import csv
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

from geo.studio.engine_v3_guard import category, graph
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read


def observation(record):
    required = {
        "platform",
        "entry",
        "model",
        "time",
        "mode",
        "intent",
        "sources",
        "order",
        "citation_position",
        "adopted",
        "evidence",
        "change",
        "confidence",
        "environment",
    }
    if set(record) != required or record["environment"] not in (
        "LOCAL",
        "SIMULATED",
        "UNVERIFIED_REPORT",
    ):
        raise ValueError("observation contract")
    if (
        datetime.fromisoformat(record["time"]).tzinfo is None
        or type(record["confidence"]) not in (int, float)
        or not 0 <= record["confidence"] <= 1
    ):
        raise ValueError("time/confidence")
    if (
        not isinstance(record["sources"], list)
        or not record["sources"]
        or len(set(record["sources"])) != len(record["sources"])
        or sorted(record["sources"]) != sorted(record["order"])
    ):
        raise ValueError("sources")
    if not isinstance(record["evidence"], str) or not record["evidence"].strip():
        raise ValueError("evidence")
    if record["citation_position"] is not None and (
        type(record["citation_position"]) is not int
        or not 1 <= record["citation_position"] <= len(record["order"])
    ):
        raise ValueError("position")
    return record | {"business": None, "training": False, "production_update": False}


def history(base, out):
    file = base / "GEO-MODEL-002-R2-HOTFIX/13_检索评价/observations.csv"
    groups = defaultdict(dict)
    summary = Counter()
    with file.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            key = tuple(
                r[k]
                for k in (
                    "pilot",
                    "family",
                    "query_id",
                    "population",
                    "ranker",
                    "budget",
                    "split",
                )
            )
            arm = r["artifact"], r["arm"]
            if arm in groups[key]:
                raise ValueError("duplicate observation")
            groups[key][arm] = r
    rows = []
    for key, block in groups.items():
        control = block["delivered", "A"]
        for (artifact, arm), r in block.items():
            if arm == "A":
                continue
            c = control["necessary_fact_coverage"]
            v = r["necessary_fact_coverage"]
            delta = float(v) - float(c) if v and c else None
            status = (
                "missing"
                if delta is None
                else "positive"
                if delta > 0
                else "negative"
                if delta < 0
                else "zero_needs_body_provenance"
            )
            summary[status] += 1
            rows.append(
                {
                    "pilot": key[0],
                    "family": key[1],
                    "query": key[2],
                    "protocol": key[3],
                    "ranker": key[4],
                    "budget": key[5],
                    "split": key[6],
                    "artifact": artifact,
                    "arm": arm,
                    "status": status,
                    "delta": delta,
                    "safety": r["safety"],
                    "authorization": "UNRESOLVED_FOR_TRAINING",
                    "fallback": None,
                    "unchanged": None,
                    "business": None,
                    "training": False,
                }
            )
    write(out / "history-layer2.csv", rows)
    print(
        summary,
        len({(x["pilot"], x["family"]) for x in rows if x["delta"] is not None}),
    )


def quality(t):
    claims = graph(t)["claims"]
    sents = [r["text"] for r in claims]
    return {
        "claims_per_k": 1000 * len(claims) / len(t),
        "extractable": sum(x["verification_status"] == "TEXT_ONLY" for x in claims),
        "named": sum(x["subject"] != "UNKNOWN" for x in claims),
        "conditions": sum(bool(x["condition"]) for x in claims),
        "duplicate": len(sents) - len(set(sents)),
    }


def run(root, out):
    history(root.parents[1], out)
    docs = {x["id"]: x for x in read(root / "sealed/design.json")}
    rows = []
    for f in sorted((out / "observed").glob("V*.json")):
        k = f.stem
        d = docs[k]
        opts = read(out / "dev" / f.name)["items"]
        q = d["questions"][0]
        baseline = quality(d["text"])
        z = read(f)
        base = next(r for r in z if r["arm"] == "A0")
        for r in z:
            a = r["arm"]
            m = r["method"]
            x = opts[a]
            receipt = next(
                p
                for p in [
                    root / "cache" / (r["request"] + ".json"),
                    out / "cache" / (r["request"] + ".json"),
                ]
                if p.exists()
            )
            manifest = read(receipt)
            if manifest["key"] != r["request"]:
                raise ValueError("receipt")
            metrics = quality(x["text"])
            rows.append(
                dict(
                    family=k,
                    topic=d["sector"],
                    industry=None,
                    intent=category(q),
                    query_index=0,
                    arm=a,
                    strategy={"LEAD": 1, "BIND": 6, "QA": 3, "ORIGINAL": 18}[m],
                    research_method=m,
                    operation="V3-dev/" + a,
                    model="Qwen2.5-1.5B",
                    engine="GE02-256-2",
                    observed_file_time=datetime.fromtimestamp(
                        receipt.stat().st_mtime, tz=UTC
                    ).isoformat(),
                    seconds=manifest["elapsed"],
                    tokens=manifest["usage"]["total_tokens"],
                    fact_risk="machine_eligible_only",
                    **{"L1_" + j: metrics[j] - v for j, v in baseline.items()},
                    L2_hit=r["hit"],
                    L3_correct=r["correct"],
                    L3_cited=r["strict"],
                    L3_parsed=r["parsed"],
                    delta=r["y"],
                    status="original"
                    if a == "A0"
                    else "unparsed"
                    if not min(r["parsed"], base["parsed"])
                    else "positive"
                    if r["y"] > 0
                    else "negative"
                    if r["y"] < 0
                    else "observed_zero",
                    L4_adoption=None,
                    human=None,
                    valid_until=None,
                )
            )
    write(out / "layered.csv", rows)
    print(Counter(r["status"] for r in rows))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
