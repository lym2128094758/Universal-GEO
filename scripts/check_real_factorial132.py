"""Run seven prospective registered strategy pairs through the isolated Studio workbench."""

import argparse
import json
from collections import Counter
from itertools import product
from pathlib import Path

from fastapi.testclient import TestClient

from geo.build_strategy import catalog, fingerprint
from geo.experiments.local_pilot_retrieval import rank
from geo.studio.api import studio
from scripts.evaluate_real119 import (
    competitors,
    evidence_coverage,
    indexed_passages,
    shown,
)
from scripts.run_pipeline099 import offline_database, write

PAIRS = {
    "summary_citation": ("OP_02B", "OP_08A"),
    "summary_conclusion": ("OP_02B", "OP_01A"),
    "entity_self_contained_paragraph": ("OP_09A", "OP_10C"),
    "table_operating_condition": ("OP_04A", "OP_04C"),
    "terminology_definition": ("OP_15A", "OP_05A"),
    "question_coverage_missing_fact": ("OP_12C", "OP_13B"),
    "headline_paragraph_adjustment": ("OP_11A", "OP_11C"),
}
PARENT = {o["operation_id"]: o["parent_strategy_id"] for o in catalog()["operations"]}
CELLS = {"00": (), "10": (0,), "01": (1,), "11_AB": (0, 1), "11_BA": (1, 0)}
BUDGETS = (80, 220)


def measure(case, body, peers):
    docs = indexed_passages(body, peers)
    ranks = rank(case["query"], docs, None)["bm25"]
    excerpts, _ = shown(docs, [r["key"] for r in ranks[:5]], 256)
    return evidence_coverage(case, excerpts)


def trial(post, case, competition, pair, name, cell, budget, order, baseline):
    revision = 1
    events = []
    body = case["source"]
    remaining = budget
    for factor in order:
        operation = pair[factor]
        if not remaining:
            events.append(
                {"assigned_operation": operation, "state": "CHARACTER_BUDGET"}
            )
            break
        proposal = post(
            "flow/plan",
            {
                "space": name,
                "name": cell,
                "revision": revision,
                "queries": [case["query"]],
                "strategies": [PARENT[operation]],
                "algorithm": "GREEDY",
                "mode": "单策略实验",
                "budget": 1,
                "edit_budget": remaining,
                "runtime_ms": 1600,
            },
        )
        matches = [x for x in proposal["actions"] if x["operation"] == operation]
        event = {
            "assigned_operation": operation,
            "source_sha256": fingerprint(body),
            "operation_candidates": len(matches),
            "stops": proposal["excluded"],
        }
        if len(matches) != 1:
            events.append(event | {"state": "UNAVAILABLE_OR_AMBIGUOUS"})
            break
        run = post(
            "flow/run",
            {
                "space": name,
                "plan": proposal["execution_id"],
                "approve": True,
                "only": matches[0]["id"],
            },
        )
        if run["publication"]:
            raise ValueError("isolated factorial cannot publish")
        cost = run["evaluation"]["cost"]["attempted_edit_characters"]
        if not 0 <= cost <= remaining:
            raise ValueError("executor exceeded the cumulative factorial edit budget")
        remaining -= cost
        event["attempted_edit_characters"] = cost
        accepted = next(
            (
                (i, step)
                for i, step in enumerate(run["rounds"], 1)
                if step["verdict"] == "PASS"
                and step["operation"] == operation
                and step["text"] != body
            ),
            None,
        )
        if accepted is None:
            events.append(
                event
                | {
                    "state": "VERIFICATION_OR_EXECUTION_STOP",
                    "rejected": run["rejected"],
                }
            )
            break
        step_index, step = accepted
        stored = post(
            "flow/feedback",
            {
                "space": name,
                "execution_id": run["execution_id"],
                "action": "accept",
                "round": step_index,
            },
        )
        if stored["result_revision"] != revision + 1:
            raise ValueError("factor failed to save independent verified variant")
        revision += 1
        body = step["text"]
        events.append(
            event
            | {
                "state": "VERIFIED_APPLIED",
                "candidate_sha256": fingerprint(body),
                "reward": measure(case, body, competition) - baseline,
                "proof": step,
            }
        )
    complete = all(e["state"] == "VERIFIED_APPLIED" for e in events) and len(
        events
    ) == len(order)
    return {
        "cell": cell,
        "complete": complete,
        "events": events,
        "final_version": revision,
        "assigned_coverage": measure(case, body, competition),
        "as_treated_coverage": measure(case, body, competition) if complete else None,
    }


def study(db, cases, pools):
    rows = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(route, payload):
            reply = client.post("/api/" + route, json=payload)
            reply.raise_for_status()
            return reply.json()

        for idx, case in enumerate(cases, 1):
            competition = pools[case["query_id"]]
            base = measure(case, case["source"], competition)
            for key, budget in product(PAIRS, BUDGETS):
                name = f"factorial-{idx}-{key}-{budget}"
                post("projects", {"name": name})
                cells = {}
                for cell, order in CELLS.items():
                    if order:
                        post(
                            "save",
                            {
                                "space": name,
                                "kind": "article",
                                "name": cell,
                                "body": {
                                    "name": cell,
                                    "text": case["source"],
                                    "query": case["query"],
                                    "format": "markdown",
                                    "frozen": [],
                                },
                            },
                        )
                    cells[cell] = trial(
                        post,
                        case,
                        competition,
                        PAIRS[key],
                        name,
                        cell,
                        budget,
                        order,
                        base,
                    )
                rows.append(
                    {
                        "family": case["family"],
                        "pair": key,
                        "total_edit_budget": budget,
                        "query_id": case["query_id"],
                        "cells": cells,
                    }
                )
    return rows


def summary(rows):
    result = {}
    for key, budget in product(PAIRS, BUDGETS):
        scope = [
            r["cells"]
            for r in rows
            if (r["pair"], r["total_edit_budget"]) == (key, budget)
        ]
        pair_result = {}
        for order in ("11_AB", "11_BA"):
            values = []
            for cells in scope:
                a, b, c, d = (
                    cells[arm]["as_treated_coverage"]
                    for arm in ("00", "10", "01", order)
                )
                if None not in (a, b, c, d):
                    values.append(d - b - c + a)
            pair_result[order] = {
                "complete_families": len(values),
                "interaction_mean": sum(values) / len(values) if values else None,
            }
        result[f"{key}/{budget}"] = {
            "operations": list(PAIRS[key]),
            "assigned_families": len(scope),
            "complete_cells": {
                c: sum(row[c]["complete"] for row in scope) for c in CELLS
            },
            "interactions": pair_result,
            "stop_reasons": dict(
                Counter(
                    e["state"] for row in scope for c in CELLS for e in row[c]["events"]
                )
            ),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("edits", type=Path)
    parser.add_argument("destination", type=Path)
    options = parser.parse_args()
    cases = json.loads(options.edits.read_text(encoding="utf8"))
    pools = competitors(cases, options.corpus)
    options.destination.mkdir(parents=True, exist_ok=True)
    with offline_database() as db:
        rows = study(db, cases, pools)
    write(options.destination / "factorial-assignments-private-local.json", rows)
    write(
        options.destination / "factorial-build132.json",
        {
            "work_package": "BUILD-132",
            "scope": "FROZEN_CMRC_WORKBENCH_FACTORIAL_FEASIBILITY",
            "article_families": len({r["family"] for r in rows}),
            "allocated_cells": len(rows) * len(CELLS),
            "comparisons": summary(rows),
            "authorized_external_facts_supplied": 0,
            "platform_observations": None,
        },
    )


if __name__ == "__main__":
    main()
