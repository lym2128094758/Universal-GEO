"""Reconcile article exits from archived jobs. An absent observation is never a zero."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from scripts.geo_research_runner import digest, store
from scripts.rd2_audit225 import read


def receipts(root, name):
    jobs = read(root / name / "ledger.json")["jobs"]
    for i in range(len(jobs)):
        j = jobs[f"{i:05}"]
        if j["status"] != "COMPLETED" or digest(j["result"]) != j["result_digest"]:
            raise ValueError("Missing or modified evidence")
        yield j["result"]


def run(root):
    old = root.parent / "GEO-AUTONOMOUS-RD-002"
    out = root / "BUILD-301"
    out.mkdir(exist_ok=True)
    scan = {r["source"]: r for r in receipts(old, "BUILD-225/scan")}
    raw = read(old / "07_全部候选与阻断原因.json")
    docs = {r["source"]: r for r in raw}
    exits = Counter()
    actions = defaultdict(Counter)
    rows = []
    for record in receipts(old, "BUILD-225/db"):
        s = scan[record["source"]]
        doc = docs[record["source"]]
        trial = record["run"]
        if not trial:
            reason = "NO_ACTION"
        elif not trial["rounds"]:
            reason = "WP13_REJECT"
        else:
            value = trial["rounds"][0]["evaluation"]["score"]
            reason = "MISSING" if value is None else "TIE" if value == 0 else "NONZERO"
        exits[reason] += 1
        for op, ev in s["auto"]["events"].items():
            actions[op].update(ev)
            actions[op]["articles"] += 1
        rows.append(
            {
                "family": doc["family"],
                "source": s["source"],
                "signals": s["signals"],
                "gold_opportunity": None,
                "strategies": [
                    o["strategy"] for o in doc["options"] if "strategy" in o
                ],
                "operations": record["actions"],
                "scanned": s["auto"],
                "outcome": reason,
                "auto_kept": bool(trial and trial["text"] != doc["original"]),
                "feedback": record["feedback_sent"],
                "same_A": s["auto"]["ops"] == s["source_track"]["ops"],
                "models": [
                    {
                        k: o.get(k)
                        for k in ("label", "status", "formed", "strict_status")
                    }
                    for o in doc["options"]
                    if "Qwen" in o["label"]
                ],
                "trace": [
                    "flow.choices",
                    "flow.audit_candidate",
                    "local_evaluation.better_checkpoint",
                ]
                if trial
                else ["flow.choices"],
            }
        )
    if len(rows) != 193 or len(docs) != 193:
        raise ValueError("Population drift")
    models = [
        r
        for folder in ("BUILD-251", "BUILD-293", "BUILD-300/answer-probe")
        for r in receipts(old, folder)
    ]
    original = list(receipts(old, "BUILD-271"))
    cells = {
        a: sum(x["observations"][a]["paragraph/256"]["visible"] for x in original)
        for a in ("A0", "A3", "A6", "A7")
    }
    splits = sum(
        sum(
            c["action"] == "RESEARCH_LAYOUT_SPLIT" and c["verdict"] == "PASS"
            for c in x["inspection"]["candidates"]
        )
        for x in original
    )
    summary = {
        "exits": dict(exits),
        "actions": dict(actions),
        "retained": sum(x["auto_kept"] for x in rows),
        "A_same": sum(x["same_A"] for x in rows),
        "model_calls": len(models),
        "paragraph_256": cells,
        "split_pass": splits,
    }
    store(out / "by-family-local.json", rows)
    store(out / "aggregate.json", summary)
    print(exits, cells, len(models), splits)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    run(p.parse_args().root)
