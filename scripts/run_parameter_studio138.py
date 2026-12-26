"""Execute the frozen parameter strategy and audit real source limitations."""

import argparse
from datetime import date
from pathlib import Path
from time import perf_counter

from fastapi.testclient import TestClient

from geo.build_strategy import fingerprint
from geo.build_strategy.parameter_matrix import PUBLIC_COMPARISON_SPEC
from geo.studio.api import studio
from scripts.epa_panel138 import SOURCE, VERSION, freeze, load_rows
from scripts.run_pipeline099 import offline_database, write


def grant(kind, owner, quote, source_version=VERSION):
    return {
        "id": kind + owner,
        "source": SOURCE,
        "attribute": kind,
        "subject": owner,
        "value": quote,
        "quote": quote,
        "source_text": quote,
        "span": [0, len(quote)],
        "grade": "A",
        "start": "2026-03-10",
        "end": "2099-01-01",
        "recorded": date.today().isoformat(),
        "authorized": True,
        "reviewed": True,
        "version": source_version,
    }


def run_case(post, case, space, treatment):
    name = "真实参数研究稿"
    original = case["original"]
    post("projects", {"name": space})
    assert (
        post(
            "save",
            {
                "space": space,
                "kind": "article",
                "name": name,
                "body": {
                    "name": name,
                    "text": original,
                    "format": "markdown",
                    "frozen": [],
                },
            },
        )
        == 1
    )
    paragraph = case["paragraph"]
    complete = "车型标签参数对比：" + paragraph
    if treatment == "altered_reading":
        reference = case["reference"]
        complete = complete.replace(
            f"{reference['reading']}MPG", f"{reference['reading'] + 1}MPG", 1
        )
    if treatment != "no_grant":
        spec = grant(PUBLIC_COMPARISON_SPEC, "车型标签", complete)
        post(
            "save",
            {"space": space, "kind": "knowledge", "name": "comparison", "body": spec},
        )
    note = grant(
        "condition_spec",
        case["reference"]["owner"],
        case["note"],
        VERSION + "-other" if treatment == "wrong_note_version" else VERSION,
    )
    post(
        "save",
        {"space": space, "kind": "knowledge", "name": "annotation", "body": note},
    )

    def plan(revision, query):
        return post(
            "flow/plan",
            {
                "space": space,
                "name": name,
                "revision": revision,
                "queries": [query],
                "strategies": ["STR_CORE_0004"],
                "algorithm": "GREEDY",
                "budget": 1,
                "mode": "单策略实验",
                "edit_budget": 600,
                "runtime_ms": 4000,
            },
        )

    def apply(proposal, op, revision):
        picks = [a for a in proposal["actions"] if a["operation"] == op]
        if not picks:
            return {"status": "UNAVAILABLE", "exclusions": proposal["excluded"]}
        if len(picks) != 1:
            raise ValueError("unexpected ambiguous proposal")
        started = perf_counter()
        run = post(
            "flow/run",
            {
                "space": space,
                "plan": proposal["execution_id"],
                "approve": True,
                "only": picks[0]["id"],
            },
        )
        exec_ms = round((perf_counter() - started) * 1000, 3)
        if run["publication"]:
            raise ValueError("offline workbench cannot publish")
        rounds = run["rounds"]
        if not rounds:
            return {
                "status": "REJECTED",
                "rejected": run["rejected"],
                "elapsed_ms": exec_ms,
            }
        (step,) = rounds
        if step["operation"] != op or step["verdict"] != "PASS":
            raise ValueError("unverified plan step cannot be accepted")
        saved = post(
            "flow/feedback",
            {
                "space": space,
                "execution_id": run["execution_id"],
                "action": "accept",
                "round": 1,
            },
        )
        if saved["result_revision"] != revision + 1:
            raise ValueError("unexpected accepted revision")
        return {
            "status": "PASS",
            "document": step["text"],
            "proof": step["postcheck"],
            "prerequisite": picks[0]["prerequisite"],
            "patches": step["patches"],
            "elapsed_ms": exec_ms,
            "added_characters": len(step["text"]) - len(step["before"]),
        }

    table = apply(plan(1, case["comparison_query"]), "OP_04A", 1)
    if table["status"] != "PASS":
        return {"table": table, "note": {"status": "MISSING_PREREQUISITE"}}
    if table["prerequisite"]["operation"] != "PUBLIC_COMPARISON_SOURCE":
        raise ValueError("public labels were handled as exclusive facts")
    note_result = apply(plan(2, case["query"]), "OP_04C", 2)
    if note_result["status"] == "PASS":
        proof = note_result["proof"]
        if (
            proof["authorized_claim"] != case["note"]
            or proof["metric"] != case["reference"]["metric"]
            or proof["table_column"] != 2
            or note_result["document"].replace("\n\n注：" + case["note"], "", 1)
            != table["document"]
        ):
            raise ValueError("independent proof does not point to the frozen city cell")
    return {
        "table": table,
        "note": note_result,
        "repeat_table_available": any(
            a["operation"] == "OP_04A"
            for a in plan(
                3 if note_result["status"] == "PASS" else 2, case["comparison_query"]
            )["actions"]
        ),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("epa_csv", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    families, screening = freeze(load_rows(args.epa_csv, args.fetch))
    chosen = families[:12]
    args.output.mkdir(parents=True, exist_ok=True)
    frozen = {
        "screening": screening,
        "assigned_family_ids": [x["family"] for x in chosen],
        "frozen_order_sha256": fingerprint("|".join(x["family"] for x in families)),
    }
    write(args.output / "design-receipt.json", frozen)
    with (
        offline_database() as db,
        TestClient(studio(db, workers=0), base_url="http://localhost") as client,
    ):

        def post(route, payload):
            response = client.post("/api/" + route, json=payload)
            if response.status_code != 200:
                raise ValueError(
                    f"Studio {route} failed with status {response.status_code}"
                )
            return response.json()

        observed = [
            c | {"workbench": run_case(post, c, f"epa138-{i}", "approved")}
            for i, c in enumerate(chosen)
        ]
        controls = {
            s: run_case(post, chosen[0], f"epa138-control-{s}", s)
            for s in ("no_grant", "altered_reading", "wrong_note_version")
        }
    if (
        controls["no_grant"]["table"]["status"] == "PASS"
        or controls["altered_reading"]["table"]["status"] == "PASS"
    ):
        raise ValueError("missing or altered evidence created a table")
    if (
        controls["wrong_note_version"]["table"]["status"] != "PASS"
        or controls["wrong_note_version"]["note"]["status"] == "PASS"
    ):
        raise ValueError("same-version note control did not stop")
    write(
        args.output / "studio-private-local.json",
        {
            "cases": observed,
            "controls": controls,
            "competitors": families[12:],
            "frozen": frozen,
        },
    )
    print(
        "public-source verified tables:",
        sum(c["workbench"]["table"]["status"] == "PASS" for c in observed),
    )
    print(
        "same-version verified notes:",
        sum(c["workbench"]["note"]["status"] == "PASS" for c in observed),
    )


if __name__ == "__main__":
    main()
