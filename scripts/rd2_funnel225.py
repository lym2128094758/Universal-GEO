"""Reconcile independent Studio DB receipts and slot traces without modifying articles."""

import argparse
from collections import Counter
from pathlib import Path

from scripts.geo_research_runner import digest, store
from scripts.rd2_audit225 import read


def completed(data):
    jobs = data["jobs"]
    rows = []
    for i in range(len(jobs)):
        job = jobs[f"{i:05}"]
        if (
            job["status"] != "COMPLETED"
            or digest(job["result"]) != job["result_digest"]
        ):
            raise ValueError("Incomplete or corrupted observation")
        rows.append(job["result"])
    return rows


def reconcile(scans, db):
    totals = {}
    for row, execution in zip(scans, db, strict=True):
        if (row["source"], row["cohort"]) != (execution["source"], execution["cohort"]):
            raise ValueError("Unpaired case")
        metrics = totals.setdefault(row["cohort"], Counter())
        metrics["imported"] += 1
        metrics["any_diagnostic"] += bool(row["signals"])
        metrics["no_automatic_action"] += not execution["actions"]
        metrics["missing_evidence_any_slot"] += any(
            "MISSING_BOUND_FACT" in t for t in row["auto"]["events"].values()
        )
        metrics["source_track_changes_set"] += (
            row["auto"]["ops"] != row["source_track"]["ops"]
        )
        metrics["manual_changes_set"] += row["auto"]["ops"] != row["manual"]["ops"]
        metrics["global_marker"] += not row["safe_prose"]
        run = execution["run"]
        if bool(run) != bool(execution["actions"]):
            raise ValueError("Missing run")
        if not run:
            continue
        if run["publication"] or execution["feedback_sent"]:
            raise ValueError("Research path cannot accept or publish")
        metrics["ran"] += 1
        metrics["body_changed"] += any(
            r["text"] != run["original"] for r in run["rounds"] + run["rejected"]
        )
        metrics["blocked_by_heading_scope"] += any(
            x["code"] == "HEADING_SCOPE_LOST"
            for r in run["rejected"]
            for x in r["issues"]
        )
        metrics["rejected_only"] += bool(run["rejected"]) and not run["rounds"]
        metrics["wp13_pass"] += bool(run["rounds"])
        metrics["auto_recommended"] += run["best"] > 0
        if run["rounds"]:
            score = run["rounds"][0]["evaluation"]["score"]
            metrics[
                "unobserved"
                if score is None
                else "zero"
                if score == 0
                else "positive"
                if score > 0
                else "negative"
            ] += 1
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    out = parser.parse_args().root / "BUILD-225"
    a, b = [completed(read(out / arm / "ledger.json")) for arm in ("scan", "db")]
    result = reconcile(a, b)
    store(out / "funnel.json", result)
    print(result)
