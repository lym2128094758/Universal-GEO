"""Visible-query and negative-control measurements, with a local evidence trace."""

import argparse
import json
from collections import Counter
from pathlib import Path

from geo.studio.bt3_binding import analyze
from geo.studio.bt3_facts import build
from geo.studio.engine_v3_guard import spans
from scripts.bt3_facts_report import documents, write

CONTROLS = {
    "keyword": ("航标馆位于东岸。", "航标馆是什么级别的学校？"),
    "owner": ("航标馆位于东岸。", "新航标馆在哪里？"),
    "event": ("航标馆于2001年落成。", "航标馆何时关闭？"),
    "date": ("航标馆于2001年落成。", "航标馆在2003年落成吗？"),
    "condition": ("航标馆仅在工作日提供借阅服务。", "航标馆周末提供哪些服务？"),
    "speaker": ("据东岸报，航标馆位于中山路。", "西岸报指出航标馆位于哪里？"),
    "polarity": ("航标馆不提供借阅服务。", "航标馆提供哪些服务？"),
    "missing": ("春日水暖。", "北岸的门票价格是多少元？"),
}


def counts(rows):
    n = len(rows)
    correct = [x for x in rows if x["complete_proof"]]
    totals = {
        "closed_answer": len(correct),
        "located_candidate": sum(bool(x["spans"]) for x in rows),
        "subject_relation_match": sum(x["relation_match"] for x in rows),
        "single_sentence_sufficient": sum(
            len(x["minimal_evidence"]) == 1 for x in correct
        ),
        "multi_sentence_necessary": sum(
            len(x["minimal_evidence"]) > 1 for x in correct
        ),
        "no_complete_support": n - len(correct),
        "premise_mismatch_signal": sum(x["status"] == "premise_mismatch" for x in rows),
        "manual_review": sum(
            x["status"] not in ("complete", "unanswerable") for x in rows
        ),
    }
    return {
        "n": n,
        "counts": totals,
        "rates": {k: v / n for k, v in totals.items()},
        "reasons": Counter(r["reason"] for r in rows),
        "states": Counter(r["status"] for r in rows),
    }


def run(projection, output):
    records = []
    for d in documents(projection):
        graph = build(d["text"], d["id"], authorized_spans=spans(d["text"]))
        result = analyze(d["text"], d["questions"], graph)
        for row in result:
            assert all(0 <= a < b <= len(d["text"]) for a, b in row["spans"])
            assert row["complete_proof"] == bool(row["minimal_evidence"])
        records.extend({"family": d["id"], **r} for r in result)
    controls = {}
    for kind, (text, q) in CONTROLS.items():
        row = analyze(text, [q], build(text, kind, authorized_spans=spans(text)))[0]
        controls[kind] = {k: row[k] for k in ("reason", "status", "complete_proof")}
        assert not row["complete_proof"]
    report = {
        "version": "bt3-binding.2",
        "historical_visible": counts(records),
        "negative_controls": controls,
        "independent_human_labels": 0,
        "scope": "Counts use visible design questions. Location includes provisional evidence. Premise mismatch is a rule signal only.",
    }
    write(output / "binding-local.json", records)
    write(output / "facts-queries.json", report)
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("projection", type=Path)
    cli.add_argument("output", type=Path)
    options = cli.parse_args()
    print(
        json.dumps(
            run(options.projection, options.output), ensure_ascii=False, indent=2
        )
    )
