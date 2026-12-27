"""Read-only candidate census and isolated Studio rehearsal for the second RD cycle."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from fastapi.testclient import TestClient

from geo.build_strategy import catalog, fingerprint
from geo.build_strategy.engine import EDIT
from geo.studio.api import studio
from geo.studio.flow import ALLOWED, SOURCE_ONLY, choices
from geo.studio.intelligence import diagnose
from geo.studio.opportunities import opportunities
from scripts.audit_core_optimization146 import MANUAL_ONLY
from scripts.geo_research_runner import run_items, store
from scripts.run_pipeline099 import offline_database


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def inputs(root):
    old = root.parent / "GEO-AUTONOMOUS-RD-001"
    mdn = (
        root.parent
        / "GEO-COMPETITION-001/BUILD-145/full-applicability/formal-census-private-local.json"
    )
    for row in read(mdn):
        yield {
            "cohort": "mdn",
            "family": row["family"],
            "text": row["source"],
            "query": row["query"],
            "historical_status": row["runs"]["A5"]["status"],
            "sector": "mdn",
        }
    questions = {}
    for q in read(old / "BUILD-189/original-only-annotations-private-local.json"):
        questions.setdefault(q["family"], q["text"])
    for row in read(old / "BUILD-187/natural-corpus-private-local.json"):
        yield {
            "cohort": "natural",
            "family": row["family"],
            "text": row["research_text"],
            "query": questions[row["family"]],
            "sector": row["sector"],
        }


def scan(row):
    text = row["text"]
    ctx = {
        "space": "rd-two",
        "queries": [row["query"]],
        "paused": [],
        "strategies": [],
        "facts": [],
        "mode": "自动推荐",
    }
    state = {
        "text": text,
        "format": "markdown",
        "frozen": [],
        "done": [],
        "edited": [],
        "bindings": {},
    }
    report = diagnose(text, ctx["queries"], extended=True)
    results = {}
    for arm, delta in (
        ("auto", {}),
        ("source_track", {"optimization_track": "A"}),
        ("manual", {"mode": "人工指定"}),
    ):
        events = defaultdict(Counter)
        options, excluded = choices(state, ctx | delta, set(), trace=events)
        results[arm] = {
            "ops": sorted({p["operation"] for p in options.values()}),
            "events": dict(events),
            "excluded": excluded,
        }
    return {
        "source": fingerprint(text),
        "cohort": row["cohort"],
        "sector": row["sector"],
        "signals": dict(Counter(s["problem_type"] for s in report["signals"])),
        "opportunities": len(opportunities(report)),
        "safe_prose": not bool(
            re.search(
                r"(?m)^[ \t]*(?:\x60{3}|~{3}|<|={3,}[ \t]*\r?$|-{3,}[ \t]*\r?$)", text
            )
        ),
        **results,
    }


def formal(client, row):
    def post(endpoint, body):
        response = client.post("/api/" + endpoint, json=body)
        if response.status_code != 200:
            raise ValueError(f"{endpoint} HTTP {response.status_code}")
        return response.json()

    space = "audit-" + fingerprint(row["family"] + row["cohort"])[:16]
    post("projects", {"name": space})
    key = {"space": space, "name": "draft"}
    body = {
        "name": "draft",
        "text": row["text"],
        "query": row["query"],
        "format": "markdown",
        "frozen": [],
    }
    rev = post("save", key | {"kind": "article", "body": body})
    if rev != 1:
        raise ValueError("Expected isolated database")
    req = key | {"revision": rev, "queries": [row["query"]]}
    layout = post("flow/source-layout", req)
    plan = post(
        "flow/plan",
        req
        | {
            "algorithm": "GREEDY",
            "mode": "自动推荐",
            "strategies": [],
            "budget": 1,
            "edit_budget": 160,
            "runtime_ms": 4000,
        },
    )
    run = None
    if plan["actions"]:
        run = post(
            "flow/run", {"space": space, "plan": plan["execution_id"], "approve": True}
        )
        if run["publication"]:
            raise ValueError("Unexpected publication")
    return {
        "cohort": row["cohort"],
        "source": fingerprint(row["text"]),
        "layout": sorted(layout),
        "actions": [p["operation"] for p in plan["actions"]],
        "model": plan.get("model"),
        "excluded": plan.get("excluded"),
        "run": run,
        "feedback_sent": False,
    }


def execute(root, mode):
    cases = list(inputs(root))
    if len({(r["cohort"], r["family"]) for r in cases}) != 193:
        raise ValueError("Unexpected development cohort")
    out = root / "BUILD-225" / mode
    identity = {"revision": "BUILD-224", "mode": mode, "protocol": "v1"}
    if mode == "db":
        with (
            offline_database() as db,
            TestClient(studio(db, workers=0), base_url="http://localhost") as client,
        ):
            ledger = run_items(cases, out, identity, lambda r: formal(client, r))
    else:
        ledger = run_items(cases, out, identity, scan)
    records = [
        j["result"] for j in ledger["jobs"].values() if j["status"] == "COMPLETED"
    ]
    if len(records) != len(cases):
        raise ValueError(f"Partial run: {len(records)} of {len(cases)}")
    summary = {}
    for group in ("natural", "mdn"):
        rows = [r for r in records if r["cohort"] == group]
        totals = {"n": len(rows)}
        if mode == "db":
            totals.update(
                planned=sum(bool(r["actions"]) for r in rows),
                executed=sum(bool(r["run"]) for r in rows),
                verdicts=dict(
                    Counter(
                        s["verdict"]
                        for r in rows
                        if r["run"]
                        for s in r["run"]["rounds"]
                    )
                ),
                operations=dict(Counter(op for r in rows for op in set(r["actions"]))),
                feedback=0,
            )
        else:
            totals.update(
                diagnosed=sum(bool(r["signals"]) for r in rows),
                unsafe_global=sum(not r["safe_prose"] for r in rows),
                **{
                    arm: sum(bool(r[arm]["ops"]) for r in rows)
                    for arm in ("auto", "source_track", "manual")
                },
            )
        summary[group] = totals
    if mode == "scan":
        matrix = []
        for op in catalog()["operations"]:
            key = op["operation_id"]
            connected = key.removeprefix("OP_") in ALLOWED
            matrix.append(
                {
                    "operation": key,
                    "strategy": op["parent_strategy_id"],
                    "name": op["name"],
                    "registered": True,
                    "executor": op["route"] in EDIT,
                    "route": op["route"],
                    "connected": connected,
                    "auto_eligible": connected and key not in MANUAL_ONLY,
                    "manual_only": key in MANUAL_ONLY,
                    "source_track": key in SOURCE_ONLY,
                    "fact_type": op["fact_type"],
                    "fact_requirement": op["required_fact_source"],
                    "live_model_in_formal_route": False,
                    "auto_scanned": sum(key in r["auto"]["events"] for r in records),
                    **{
                        arm: sum(key in r[arm]["ops"] for r in records)
                        for arm in ("auto", "source_track", "manual")
                        if arm != "source_track"
                    },
                }
            )
        store(out / "matrix.json", matrix)
    store(out / "aggregate.json", summary)
    print(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("mode", choices=("db", "scan"))
    args = parser.parse_args()
    execute(args.root, args.mode)
