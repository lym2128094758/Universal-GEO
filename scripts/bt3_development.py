"""Replay two immutable historical panels. Exclude evaluation questions and responses."""

import json
import sys
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.bt3_engine import VERSION, preview
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read, store


def measure(body):
    rows = body["candidates"]
    edits = [r for r in rows if r["id"] != "noop"]
    good = [r for r in edits if r["rankable"] and r["substantive"]]
    chosen = next(r for r in rows if r["id"] == body["selected_id"])
    return dict(
        family=body["id"],
        **body["dedup"],
        authorized=sum(r["qualification"]["level"] >= 1 for r in edits),
        operation_pass=sum(
            all(rule["state"] == "AUTO_PASS" for rule in r["proof"]["rules"])
            for r in edits
            if r["operation"].startswith("bt3-")
        ),
        whole_pass=sum(r["wp13"] and r["gate"] == "PASS" for r in edits),
        substantive=len(good),
        strategies=len({r["strategy"] for r in good}),
        new_substantive=sum(r["operation"].startswith("bt3-") for r in good),
        selected=chosen["operation"],
        changed=int(chosen["text"] != body["original"]),
        failures=sum(r["state"] == "ERROR" for r in body["attempts"]),
    )


def evaluate(root, version, filename, as_of):
    folder = next(root.glob("11_*")) / version
    folder.mkdir(exist_ok=True, parents=True)
    docs = read(next(root.glob("10_*")) / (filename + ".json"))
    rows = []
    operations = Counter()
    selected = Counter()
    proofs = []
    for d in docs:
        name = d["id"]
        path = folder / (name + ".json")
        if path.exists():
            body = read(path)
            if (
                body["original"] != d["text"]
                or body["questions"] != d["questions"]
                or body["as_of"] != as_of
                or body["selector_version"] != VERSION
                or body["source_hash"] != fingerprint(d["text"])
            ):
                raise ValueError("stale replay")
        else:
            source = d["text"]
            ordinary = (
                next((root.parent / "GEO-V4-FIX-001").glob("17_*"))
                / "ordinary"
                / (name + ".json")
            )
            ext = {
                k: {"text": v.get("text")}
                for k, v in read(ordinary).items()
                if k in ("A1", "A2")
            }
            body = preview(
                source, d["questions"], article_id=name, external=ext, as_of=as_of
            )
            body.update(id=name, as_of=as_of, source_hash=fingerprint(source))
            store(path, body)
        metric = measure(body)
        rows.append(metric)
        selected[metric["selected"]] += 1
        for r in body["candidates"]:
            if r["rankable"] and r["substantive"]:
                operations[r["operation"]] += 1
            proofs.append(
                {
                    "family": name,
                    "slot": r["id"],
                    "operation": r["operation"],
                    "gate": r["gate"],
                    "wp": int(r["wp13"]),
                    "level": r["qualification"]["level"],
                    "rankable": int(r["rankable"]),
                    "substantive": int(r["substantive"]),
                    "chosen": int(body["selected_id"] == r["id"]),
                    "flags": "|".join(r["proof"]["reasons"]),
                }
            )
        print(name, metric["substantive"], metric["selected"], flush=True)
    write(folder / (filename + ".csv"), rows)
    write(folder / (filename + "-pool.csv"), proofs)
    counts = {
        "families": len(rows),
        "one": sum(r["substantive"] > 0 for r in rows),
        "two": sum(r["substantive"] > 1 for r in rows),
        "operations": dict(operations),
        "selected": dict(selected),
        "totals": {
            k: sum(r[k] for r in rows)
            for k in rows[0]
            if k not in ("family", "selected")
        },
    }
    store(folder / (filename + "-summary.json"), counts)
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == "__main__":
    for filename in ("dev48", "review152"):
        evaluate(Path(sys.argv[1]), sys.argv[2], filename, sys.argv[3])
