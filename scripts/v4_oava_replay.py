"""Recompute V3 guards and classify conflicts. Private proof sidecars must stay local."""

import gzip
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.engine_v3_guard import LABELS, certify, render
from geo.studio.engine_v3_lab import proposals
from geo.studio.engine_v4_oava import assess
from scripts.bt_history import ROOT, table
from scripts.engine_v2_width import write
from scripts.engine_v3_safety import samples
from scripts.rd2_audit225 import read


def causes(g, op, state):
    labels = set()
    flags = set(g["findings"])
    reasons = set(g["reasons"])
    if (g["shadow"] == "PROVED") != (g["wp13"] == "PASS"):
        labels.add("VALIDATOR_DISAGREEMENT")
    if "UNSUPPORTED_CLAIM" in flags and op in LABELS:
        labels.add("DISPLAY_LABEL_CANDIDATE")
    if flags & {"HEADING_UNBOUND", "STRUCTURE_CHANGE_REQUIRES_REVIEW"}:
        labels.add("PRESENTATION_SCOPE")
    if reasons & {
        "CROSS_SENTENCE",
        "CONTEXT",
        "ORDER",
        "INDEPENDENCE_UNKNOWN",
        "LINKED_SCOPE",
    }:
        labels.add("UNRESOLVED_RELATION")
    if reasons & {"QUERY_PREMISE", "SUBJECT", "NOT_UNIQUE", "TABLE_SCOPE"}:
        labels.add("INSUFFICIENT_BINDING")
    # certify passes one whole-document patch and no route ID to WP13.
    # That does not mean the V3 structural proof lacked a source span.
    labels.update({"LEGACY_WHOLE_PATCH", "LEGACY_NO_OP_ID"})
    if state == "HARD_BLOCK":
        labels.add("OAVA_CONTRACT_FAILURE")
    return sorted(labels)


def replay(root, out):
    folder = out / "proof-local"
    folder.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    rows = []
    frozen = {
        (r["family"], int(r["idx"])): r
        for r in table(ROOT / "breakthrough001/candidates.csv")
    }
    assert len(frozen) == 2253
    for f in sorted((root / "records").glob("*.json")):
        data = read(f)
        doc = data["design"]
        t = doc["text"]
        qs = doc["questions"]
        k = doc["id"]
        items = data["rows"]
        if data["diagnosis"]["blocked"]:
            assert not items and data["raw"] == 0 and not any(g == k for g, _ in frozen)
            continue
        seen = {t}
        remade = []
        for op, rs, q in proposals(t, qs, list(range(1, 16))):
            v = render(t, op, rs, q)
            if v in seen:
                continue
            seen.add(v)
            remade.append((op, rs, q, v))
        assert len(remade) == len(items)
        details = []
        for j, (r, (op, rs, q, v)) in enumerate(zip(items, remade, strict=True)):
            assert r["text"] == v and r["op"] == "R3." + op
            args = {"authorized": True, "version": fingerprint(t), "queries": qs}
            g = certify(t, v, op, rs, q, **args)
            assert json.loads(json.dumps(g)) == r["gate"], (k, j, op)
            orig = frozen[k, j]
            assert (g["wp13"], g["shadow"], int(g["eligible"])) == (
                orig["legacy"],
                orig["shadow"],
                int(orig["joint"]),
            )
            a = assess(t, v, op, rs, q, detail=True, **args)
            statuses = causes(g, op, a["state"])
            rows.append(
                {
                    "family": k,
                    "idx": j,
                    "operation": op,
                    "route": a["route"],
                    "wp13": g["wp13"],
                    "shadow": g["shadow"],
                    "joint": int(g["eligible"]),
                    "legacy_findings": "|".join(g["findings"]),
                    "old_reasons": "|".join(g["reasons"]),
                    "conflicts": "|".join(statuses),
                    "oava": a["state"],
                    "risks": "|".join(a["reasons"]),
                    "natural_truth": "UNKNOWN",
                    "approved": 0,
                }
            )
            details.append(a)
        tmp = folder / (k + ".tmp")
        with gzip.open(tmp, "wt", encoding="utf8") as fp:
            json.dump(details, fp, ensure_ascii=False)
        tmp.replace(folder / (k + ".json.gz"))
        if len(rows) % 50 < 16:
            print(k, len(rows), round(time.monotonic() - start, 2), flush=True)
    assert len(rows) == 2253
    write(out / "oava-conflicts.csv", rows)
    by = defaultdict(list)
    for r in rows:
        by[r["operation"]].append(r)
    report = []
    for op, items in sorted(by.items()):
        count = Counter(r["oava"] for r in items)
        report.append(
            {
                "op": op,
                "n": len(items),
                "wp": sum(r["wp13"] == "PASS" for r in items),
                "proof": sum(r["shadow"] == "PROVED" for r in items),
                "joint": sum(r["joint"] for r in items),
                "auto": count["AUTO_PASS"],
                "review": count["REVIEW_REQUIRED"],
                "hard": count["HARD_BLOCK"],
                "newly_proved": sum(
                    not r["joint"] and r["oava"] == "AUTO_PASS" for r in items
                ),
                "demoted": sum(r["joint"] and r["oava"] != "AUTO_PASS" for r in items),
            }
        )
    write(out / "oava-operations.csv", report)
    print(report)
    print(Counter(r["oava"] for r in rows), round(time.monotonic() - start, 2))


def old(out):
    rows = []
    for i, (_, label, kind, t, v, op, rs, q) in enumerate(samples()):
        a = assess(t, v, op, rs, q, authorized=True, version=fingerprint(t))
        rows.append(
            {
                "id": i,
                "label": label,
                "group": kind,
                "state": a["state"],
                "risks": "|".join(a["reasons"]),
            }
        )
    assert len(rows) == 750
    write(out / "oava-historical.csv", rows)
    print(Counter((r["label"], r["state"]) for r in rows))


if __name__ == "__main__":
    root, out = map(Path, sys.argv[1:])
    old(out)
    replay(root, out)
