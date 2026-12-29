"""BT005 D10/D11. Replay historical natural edits, planning only if admissible."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from geo.studio import bt5_edits as edits
from geo.studio import bt5_safety as safety
from scripts.bt2_rank_audit import save, write
from scripts.bt5_env import pack_ge02_context
from scripts.rd3_runner import file_hash


def catalog():
    with Path("research/review/core-breakthrough004/matrix-operations.csv").open(
        encoding="utf-8-sig"
    ) as stream:
        return {r["operation"]: r["strategy"] for r in csv.DictReader(stream)}


def assess_step(source, row, questions):
    gate = safety.assess(source, row["text"], questions)
    operation = edits.verify_operation(source, row)
    if (
        gate["authorized_for_save"]
        or gate["publish"]
        or row["authorized_for_save"]
        or row["publish"]
    ):
        raise ValueError("unexpected production permission")
    passed = (
        operation
        and row["restored"]
        and row["state"] == "AUTO_PASS"
        and gate["state"] == "AUTO_PASS"
        and row["eligible"]
    )
    return {
        "proved": int(operation),
        "restored": int(row["restored"]),
        "gate": gate["state"],
        "reason": "|".join(dict.fromkeys(row["reasons"] + gate["reasons"])),
        "risk": gate["dimensions"]["fact"],
        "reviewable": int(gate["reviewable"]),
        "eligible": int(passed),
    }


def opportunities(rows):
    return {
        r["mechanism"]
        for r in rows
        if r["mechanism"] != "joint_restructure" and r["changed"] and r["eligible"]
    }


def visible(body, qs, anchors):
    return [
        int(
            any(
                k.startswith("T") and anchor in v
                for k, v in pack_ge02_context(body, q, budget=256)["parts"].items()
            )
        )
        for q, anchor in zip(qs, anchors, strict=True)
    ]


def measure_family(d, anchors, out):
    text = d["text"]
    qs = d["questions"]
    result = edits.generate_edits(text, qs, mode="deep", budget=100)
    if (
        not result
        or result[0]["text"] != text
        or result[0]["mechanism"] != "noop"
        or len(result) > 100
    ):
        raise ValueError("invalid baseline or proposal ceiling reached")
    base = visible(text, qs, anchors)
    rows = []
    local = []
    mapping = catalog()
    bodies = {}
    for candidate in result[1:]:
        operation = candidate["operation_reference"]
        record = assess_step(text, candidate, qs)
        after = visible(candidate["text"], qs, anchors)
        steps = candidate["proof"].get("steps", [])
        if steps:
            first = assess_step(text, steps[0], qs)
            second = assess_step(steps[0]["text"], steps[1], qs)
            if not (first["eligible"] and second["eligible"]):
                record["eligible"] = 0
        rows.append(
            {
                "family": d["id"],
                "candidate": candidate["id"],
                "body": bodies.setdefault(candidate["text"], len(bodies) + 1),
                "edit_mode": candidate["proof"]["mode"],
                "edit_version": candidate["version"],
                "mechanism": candidate["mechanism"],
                "strategy_ref": mapping[operation],
                "operation_ref": operation,
                "dsl_executed": int(candidate["dsl_executed"]),
                "steps": "+".join(s["mechanism"] for s in steps),
                "changed": int(text != candidate["text"]),
                **record,
                "primary_delta": after[0] - base[0],
                "secondary_delta": after[1] - base[1],
                "answer_delta": None,
                "citation_delta": None,
                "production": False,
            }
        )
        local.append({"proposal": candidate, "adjudication": record, "visible": after})
    save(out, {"source": d, "base": base, "results": local, "ledger": rows})
    return rows


def summarize(rows, n=200):
    results = []
    for mechanism in edits.MECHANISMS:
        group = [r for r in rows if r["mechanism"] == mechanism]
        results.append(
            {
                "mechanism": mechanism,
                "registered_reference": "OP_" + edits.REFERENCE[mechanism],
                "families": n,
                "triggered_families": len({r["family"] for r in group}),
                "proposals": len(group),
                "changed": sum(r["changed"] for r in group),
                "operation_proved": sum(r["proved"] for r in group),
                "whole_pass": sum(r["gate"] == "AUTO_PASS" for r in group),
                "eligible": sum(r["eligible"] for r in group),
                "reviewable": sum(r["reviewable"] for r in group),
                "primary_up": sum(r["primary_delta"] > 0 for r in group),
                "primary_down": sum(r["primary_delta"] < 0 for r in group),
                "secondary_up": sum(r["secondary_delta"] > 0 for r in group),
                "secondary_down": sum(r["secondary_delta"] < 0 for r in group),
                "answer_n": 0,
                "citation_n": 0,
            }
        )
    return results


def run(old, out):
    path = next(old.glob("31_*/history.json"))
    docs = json.loads(path.read_bytes())
    if [d["id"] for d in docs] != [f"F{i:03}" for i in range(1, 201)]:
        raise ValueError("history identity")
    sources = [
        path,
        Path(edits.__file__),
        Path(safety.__file__),
        Path(__file__),
        Path("scripts/bt5_env.py"),
    ]
    pins = {p.name: file_hash(p) for p in sources}
    local = (
        out
        / "history"
        / hashlib.sha256(json.dumps(pins, sort_keys=True).encode()).hexdigest()[:12]
    )
    local.mkdir(parents=True, exist_ok=True)
    previous = next((old.parent / "GEO-CORE-BREAKTHROUGH-003").glob("11_*/v5"))
    rows = []
    panel = []
    for i, d in enumerate(docs):
        visible_source = json.loads((previous / (d["id"] + ".json")).read_bytes())
        if (
            visible_source["original"] != d["text"]
            or visible_source["questions"] != d["questions"]
        ):
            raise ValueError("source mismatch")
        anchors = [x["evidence"] for x in visible_source["diagnosis"]]
        dest = local / (d["id"] + ".json")
        if dest.exists():
            record = json.loads(dest.read_bytes())
            if record["source"] != d:
                raise ValueError("checkpoint drift")
            group = record["ledger"]
        else:
            group = measure_family(d, anchors, dest)
        rows.extend(group)
        available = opportunities(group)
        panel.append(
            {
                "family": d["id"],
                "proposals": len(group),
                "single_types": len(
                    {
                        r["mechanism"]
                        for r in group
                        if r["mechanism"] != "joint_restructure"
                    }
                ),
                "eligible_types": len(available),
                "eligible_names": "|".join(sorted(available)),
                "joint": sum(r["mechanism"] == "joint_restructure" for r in group),
                "planner_input": int(len(available) >= 2),
                "retained": "NO_OP" if not available else "REQUIRES_REVIEW",
            }
        )
        if i % 10 == 0:
            print(i, len(rows), flush=True)
    write(out / "planning-candidates.csv", rows)
    write(out / "planning-methods.csv", summarize(rows, len(docs)))
    dest = out.parent / "28_动态规划与多轮收益"
    dest.mkdir(exist_ok=True)
    write(dest / "planning-opportunities.csv", panel)
    result = {
        "families": len(docs),
        "candidates": len(rows),
        "families_two_proposed": sum(r["single_types"] >= 2 for r in panel),
        "families_one_eligible": sum(r["eligible_types"] >= 1 for r in panel),
        "families_two_eligible": sum(r["planner_input"] for r in panel),
        "methods": [
            "fixed_single",
            "best_single",
            "greedy",
            "static_cp_sat",
            "rolling",
            "beam",
            "small_exact",
        ],
        "planning_status": "NOT_RUN_NO_ELIGIBLE_INPUT"
        if not any(r["planner_input"] for r in panel)
        else "PENDING",
        "production": False,
        "generation_calls": 0,
    }
    save(dest / "planning-summary.json", result)
    save(local / "pins.json", pins)
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("bt004", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    print(run(args.bt004, args.output))
