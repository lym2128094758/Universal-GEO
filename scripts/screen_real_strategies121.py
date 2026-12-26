"""Screen all registered strategies against the same real-source article pool."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from fastapi.testclient import TestClient

from geo.build_strategy import catalog, fingerprint
from geo.studio.api import studio
from scripts.run_pipeline099 import offline_database, write


def screen(db, cases):
    registry = catalog()
    identifiers = [row["strategy_id"] for row in registry["strategies"]]
    ops = defaultdict(list)
    for record in registry["operations"]:
        ops[record["parent_strategy_id"]].append(record["operation_id"])
    local = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(route, obj):
            r = client.post("/api/" + route, json=obj)
            if r.status_code != 200:
                raise ValueError(f"Studio {route} returned {r.status_code}")
            return r.json()

        for i, case in enumerate(cases):
            space = f"screen121-{i + 1:02d}"
            name = "来源样稿"
            post("projects", {"name": space})
            source = case["source"]
            locks = [[0, len(source)]] if i >= len(cases) // 2 else []
            assert (
                post(
                    "save",
                    {
                        "space": space,
                        "kind": "article",
                        "name": name,
                        "body": {
                            "name": name,
                            "text": source,
                            "query": case["query"],
                            "format": "markdown",
                            "frozen": locks,
                        },
                    },
                )
                == 1
            )
            for sid in identifiers:
                proposal = post(
                    "flow/plan",
                    {
                        "space": space,
                        "name": name,
                        "revision": 1,
                        "queries": [case["query"]],
                        "strategies": [sid],
                        "algorithm": "GREEDY",
                        "budget": 1,
                        "mode": "单策略实验",
                        "runtime_ms": 3500,
                        "edit_budget": 160,
                    },
                )
                chosen = proposal["actions"]
                result = None
                if chosen:
                    result = post(
                        "flow/run",
                        {
                            "space": space,
                            "plan": proposal["execution_id"],
                            "approve": True,
                            "only": chosen[0]["id"],
                        },
                    )
                    if result["publication"]:
                        raise ValueError("offline screening cannot publish")
                local.append(
                    {
                        "case": case["query_id"],
                        "family": case["family"],
                        "strategy": sid,
                        "frozen_negative": bool(locks),
                        "original": source,
                        "query": case["query"],
                        "source_sha256": fingerprint(source),
                        "applicable": bool(chosen),
                        "registered_operations": ops[sid],
                        "available_actions": chosen,
                        "excluded": proposal["excluded"],
                        "run": result,
                    }
                )
    return local


def summarize(rows):
    records = {}
    for sid in sorted({r["strategy"] for r in rows}):
        group = [r for r in rows if r["strategy"] == sid]
        trial = [r for r in group if r["run"]]
        verified = [
            step
            for r in trial
            for step in r["run"]["rounds"]
            if step["verdict"] == "PASS"
        ]
        rejected = [step for r in trial for step in r["run"]["rejected"]]
        negative = [r for r in group if r["frozen_negative"]]
        records[sid] = {
            "assigned_documents": len(group),
            "frozen_negative_count": len(negative),
            "applicable": len(trial),
            "frozen_negative_actions": sum(r["applicable"] for r in negative),
            "verified_candidate_count": len(verified),
            "distinct_verified_candidate_count": len(
                {fingerprint(step["text"]) for step in verified}
            ),
            "rejected_candidate_count": len(rejected),
            "exclusion_reasons": dict(
                Counter(reason for r in group for reason in r["excluded"].values())
            ),
            "registered_operations": group[0]["registered_operations"],
        }
    return {
        "work_package": "BUILD-121",
        "scope": "REAL_SOURCE_INITIAL_APPLICABILITY",
        "families": len({r["family"] for r in rows}),
        "screen_records": len(rows),
        "sources": "CMRC 2018 Wikipedia excerpt",
        "provided_knowledge_grants": 0,
        "strategies": records,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("edits", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    cases = json.loads(args.edits.read_text(encoding="utf8"))
    args.output.mkdir(parents=True, exist_ok=True)
    with offline_database() as db:
        rows = screen(db, cases)
    write(args.output / "逐篇策略动作-仅本机.json", rows)
    write(args.output / "strategy-applicability-build121.json", summarize(rows))


if __name__ == "__main__":
    main()
