"""Replay the FIX-001 archive and measure a one-predicate erratum without generation."""

import argparse
import csv
import json
import os
from collections import Counter, defaultdict
from difflib import unified_diff
from math import comb
from pathlib import Path

from geo.build_lab.mvp_engine import prompt
from geo.build_strategy import fingerprint
from geo.studio.fix001_select import select
from scripts.bt_infer import peers, search
from scripts.engine_v2_width import write
from scripts.fix001_trial import cohort, dirs, frozen
from scripts.rd2_audit225 import read
from scripts.rd4_matrix421 import grade
from scripts.rd4_score471 import score

ARMS = ("B0", "rawGEO", "B1", "B8", "B9", "common_fixed")
CORRECTED = "common_fixed_by_operation"
MEASURES = ("changed", "parsed", "correct", "adopted", "hit", "complete")
NAMED = {"F018", "F043", "F046", "F049", "F059", "F076", "F125", "F136", "F160", "F180"}
PUBLIC = Path("research/review/engine-v4-fix001")
# Keep this historical address pinned to the original code. The corrected result
# is a separate analysis and does not overwrite any archived decisions.


def eligible_instances(preview):
    rows = []
    seen = set()
    for row in preview["candidates"]:
        if row["id"] != "noop" and not (
            row["eligible"]
            and row["qualification"]["recommend"]
            and row["wp13"]
            and row["gate"] == "PASS"
            and row["proof"]["state"] == "AUTO_PASS"
        ):
            continue
        if row["text"] in seen:
            continue
        seen.add(row["text"])
        rows.append(row)
    if not rows or rows[0]["id"] != "noop":
        raise ValueError("no original fallback")
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("duplicate instance")
    return rows


def corrected_fixed(preview, rows=None):
    """Keep the historical first-match rule and qualification. Match the operation."""
    rows = eligible_instances(preview) if rows is None else rows
    original = rows[0]
    if not original["eligible"]:
        return original
    return next((r for r in rows if r["operation"] == "E06"), original)


def verify_answer(receipt, request, model, snap, ref):
    expected_prompt = prompt(ref["query"], snap)
    expected_hash = fingerprint(
        json.dumps([model, "answer", expected_prompt, 165, 137, 0], ensure_ascii=False)
    )
    if (
        request != expected_hash
        or receipt["key"] != expected_hash
        or receipt["model_version"] != model
        or receipt["prompt"] != expected_prompt
        or receipt["prompt_hash"] != fingerprint(expected_prompt)
    ):
        raise ValueError("wrong historical request")
    target = [
        (snap["roles"][i], text)
        for i, text in snap["parts"].items()
        if snap["roles"][i].startswith("T")
    ]
    evidence = grade(target, ref)
    result = score(receipt["raw"], receipt["finish"], snap, ref)
    frozen_values = {k: int(result[k]) for k in ("parsed", "correct", "adopted")}
    frozen_values.update(hit=evidence["hit"], complete=evidence["joint"])
    return frozen_values, result


def compare_family(root, doc, documents, refs, record, responses, public, model, name):
    targets = record["versions"]
    key = doc["id"]
    raw = {(r["role"], r["arm"]): r for r in responses}
    if len(raw) != len(responses) or set(raw) != {
        (i, arm) for i in range(len(refs)) for arm in targets
    }:
        raise ValueError("missing or repeated arm")
    assert len(refs) in (1, 2)
    assert record["preview"]["original"] == targets["B0"] == doc["text"]
    assert record["preview"]["questions"] == doc["questions"]
    nearby = peers(doc, documents)
    replay = {}
    receipts = {}
    for (role, arm), answer in raw.items():
        body, req = targets[arm], answer["request"]
        if (role, body) not in replay:
            r = read(root / "cache" / (req + ".json"))
            snap = search(body, nearby, refs[role])
            metrics, parsed = verify_answer(r, req, model, snap, refs[role])
            replay[role, body] = (req, metrics)
            receipts[role, arm] = {"request": r, "scores": parsed, "retrieval": snap}
        first, metrics = replay[role, body]
        if (role, arm) not in receipts:
            receipts[role, arm] = {"duplicate_request": first}
        x = public.pop((name, key, role, arm))
        expected_change = int(body != doc["text"])
        assert first == req and answer["family"] == key
        assert expected_change == answer["changed"] == int(x["changed"])
        for metric, val in metrics.items():
            assert (
                answer[metric] == val == (None if x[metric] == "" else int(x[metric]))
            )
    return raw, receipts


def paired(rows, left, right, key):
    d = Counter(x[left][key] - x[right][key] for x in rows)
    n = d[1] + d[-1]
    p = min(1.0, 2 * sum(comb(n, k) for k in range(min(d[1], d[-1]) + 1)) / 2**n)
    return {"wins": d[1], "losses": d[-1], "ties": d[0], "p_two_sided": p}


def as_metric(row, substantive):
    return {k: row[k] for k in MEASURES} | {"substantive": int(substantive)}


def audit_case(root, document, refs, selected, raw, receipts, picked, out):
    """Store complete evidence locally. Public tables read metric bits only."""
    key = document["id"]
    rows = {row["id"]: row for row in selected["preview"]["candidates"]}
    k = "candidate:" + picked["id"]
    relevant = (*ARMS, k)
    assert picked["qualification"]["level"] == 3 and picked["strategy"] == 3
    assert picked["proof"]["state"] == "AUTO_PASS" and picked["wp13"]
    assert picked["qualification"]["recommend"]
    assert not any(picked["qualification"][p] for p in ("save", "publish", "export"))
    for a, b in picked["ranges"]:
        assert document["text"][a:b] in picked["text"]
    original = document["text"]
    variants = selected["versions"]
    assert picked["text"] == variants[k]
    before, after = (
        original.splitlines(keepends=True),
        picked["text"].splitlines(keepends=True),
    )
    reqs = {
        r["request"]
        for (role, arm), r in raw.items()
        if arm in relevant and (role, arm) in receipts
    }
    proof = {
        "family": key,
        "design": document,
        "notes": selected["preview"]["diagnosis"],
        "candidate": picked,
        "fixed_first_instance": picked["id"],
        "instances": {
            a: rows[v] for a, v in selected["decisions"].items() if a in ARMS
        },
        "versions": {a: variants[a] for a in relevant},
        "comparison": list(
            unified_diff(before, after, fromfile="original", tofile=picked["id"])
        ),
        "hidden": refs,
        "scores": [r for (_, arm), r in raw.items() if arm in relevant],
        "receipts": {h: read(root / "cache" / (h + ".json")) for h in sorted(reqs)},
        "replayed": {
            f"{role}:{a}": r for (role, a), r in receipts.items() if a in relevant
        },
        "production_approved": False,
    }
    save_json(out / (key + ".json"), proof)


def write_summary(output, cases_out, report_out, outcomes, tally, ten, counter):
    assert {r["family"] for r in ten if r["cohort"] == "natural"} == NAMED
    totals = []
    pairs = []
    nine = []
    for (name, role), items in sorted(outcomes.items()):
        for arm in (*ARMS, CORRECTED):
            total = {
                k: sum(int(x[arm][k] or 0) for x in items)
                for k in (*MEASURES, "substantive")
            }
            totals.append(
                {"cohort": name, "role": role, "arm": arm, "n": len(items)} | total
            )
        for left, right in (
            (CORRECTED, "common_fixed"),
            ("B9", "B0"),
            ("B9", CORRECTED),
            ("B8", CORRECTED),
        ):
            for k in ("correct", "adopted"):
                value = paired(items, left, right, k)
                pairs.append(
                    {
                        "cohort": name,
                        "role": role,
                        "left": left,
                        "right": right,
                        "metric": k,
                        "n": len(items),
                    }
                    | value
                )
    old = {(r["cohort"], r["role"], r["arm"]): r for r in totals}
    expected = {
        "B0": (0, 62, 22, 0),
        "rawGEO": (131, 64, 26, 131),
        "B1": (166, 73, 35, 166),
        "B8": (61, 63, 20, 0),
        "B9": (22, 64, 27, 9),
        "common_fixed": (0, 62, 22, 0),
        CORRECTED: (10, 63, 26, 10),
    }
    for a, expected_values in expected.items():
        assert (
            tuple(
                old["natural", 0, a][k]
                for k in ("changed", "correct", "adopted", "substantive")
            )
            == expected_values
        )
    assert (
        tally["natural"]["l3_families"],
        tally["natural"]["l3_two_families"],
        tally["natural"]["substantive_families"],
        tally["natural"]["two_substantive_families"],
    ) == (189, 158, 10, 0)
    for name in ("natural", "opportunity"):
        for row in ten:
            if row["cohort"] == name and row["b9_id"] == row["instance_id"]:
                nine.append(row)
    before = sum(r["b0_adopted0"] for r in nine if r["cohort"] == "natural")
    after = sum(r["b9_adopted0"] for r in nine if r["cohort"] == "natural")
    assert (before, after) == (1, 5)
    for name, rows in [
        ("bt01-erratum.csv", totals),
        ("bt01-pairs.csv", pairs),
        ("bt01-misses.csv", ten),
    ]:
        write(output / name, rows)
        if report_out:
            write(report_out / name, rows)
    result = {
        "replayed": dict(counter),
        "tally": {k: dict(v) for k, v in tally.items()},
        "natural_b9_short_subset": {"n": 9, "before": before, "after": after},
        "new_model_requests": 0,
        "meaning": "historical_posthoc_erratum",
    }
    save_json(output / "bt01-audit.json", result)
    save_json(
        cases_out / "index.json",
        {"files": sorted(x.name for x in cases_out.glob("F*.json"))},
    )
    print(json.dumps(result, ensure_ascii=False))


def save_json(path, data):
    staged = path.with_suffix(".tmp")
    staged.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    staged.replace(path)


def metrics_subset(raw, role, arm, rows, selected):
    match = {x["text"]: x for x in rows.values() if x["eligible"]}
    body = selected["versions"][arm]
    spot = match.get(body)
    sub = spot["substantive"] if spot else body != selected["preview"]["original"]
    return as_metric(raw[role, arm], sub)


def audit(root, output, cases_out, report_out):
    output.mkdir(parents=True, exist_ok=True)
    cases_out.mkdir(parents=True, exist_ok=True)
    if report_out:
        report_out.mkdir(parents=True, exist_ok=True)
    model_path = next(root.parent.glob("GEO-ENGINE-V4/18_*/fit/reward-model.json"))
    os.environ["GEO_V4_REWARD_PATH"] = str(model_path)
    with (PUBLIC / "fix09-scores.csv").open(encoding="utf-8-sig", newline="") as f:
        public = {
            (r["cohort"], r["family"], int(r["role"]), r["arm"]): r
            for r in csv.DictReader(f)
        }
    outcomes = defaultdict(list)
    tally = defaultdict(Counter)
    ten = []
    counter = Counter()
    for root_dir in dirs(root):
        name = cohort(root_dir)
        manifest = read(root_dir / "preregistration.json")
        os.environ["GEO_V4_REWARD_SHA256"] = manifest["reward"]
        model = manifest["model"]["qwen25_15b"]
        docs = frozen(root_dir)
        reference = read(root_dir / "sealed/hidden-local.json")
        c = tally[name]
        for doc in docs:
            k = doc["id"]
            file = k + ".json"
            record = read(root_dir / "chosen" / file)
            p = record["preview"]
            history = {r["id"]: r for r in p["candidates"]}
            assert len(history) == len(p["candidates"])
            choices, pred = select(p)
            assert choices == record["decisions"]
            assert all(pred[i] == history[i]["prediction"] for i in pred)
            shared = eligible_instances(p)
            old, fixed = history[choices["common_fixed"]], corrected_fixed(p, shared)
            edits = [row for row in shared if row["id"] != "noop" and row["eligible"]]
            nsub = sum(r["substantive"] for r in edits)
            c["families"] += 1
            c["l3_families"] += bool(edits)
            c["l3_two_families"] += len(edits) >= 2
            c["l3_edits"] += len(edits)
            c["substantive_families"] += nsub > 0
            c["two_substantive_families"] += nsub >= 2
            c["historical_instance_e06"] += sum(
                r["id"] == "E06" for r in history.values()
            )
            c["eligible_instance_e06"] += sum(r["id"] == "E06" for r in edits)
            c["eligible_operation_e06"] += sum(r["operation"] == "E06" for r in edits)
            c["id_operation_mismatches_all"] += sum(
                r["operation"] != r["id"] for r in history.values()
            )
            c["short_instance_mismatches_all"] += sum(
                r["operation"] == "E06" and r["id"] != "E06" for r in history.values()
            )
            c["affected_families"] += old["id"] != fixed["id"]
            raw, receipts = compare_family(
                root_dir,
                doc,
                docs,
                reference[k]["hidden"][:2],
                record,
                read(root_dir / "qwen25_15b" / file),
                public,
                model,
                name,
            )
            counter["scores"] += len(raw)
            counter["families"] += 1
            fixed_arm = "candidate:" + fixed["id"] if fixed["id"] != "noop" else "B0"
            for i in range(len(reference[k]["hidden"][:2])):
                measured = {a: metrics_subset(raw, i, a, history, record) for a in ARMS}
                measured[CORRECTED] = as_metric(raw[i, fixed_arm], fixed["substantive"])
                outcomes[name, i].append(measured)
            if old["id"] == fixed["id"]:
                continue
            r = {
                "cohort": name,
                "family": k,
                "instance_id": fixed["id"],
                "operation": fixed["operation"],
                "strategy": fixed["strategy"],
                "l3": fixed["qualification"]["level"],
                "whole_gate": fixed["gate"],
                "proof": fixed["proof"]["state"],
                "route": fixed["proof"].get("route"),
                "b8_id": choices["B8"],
                "b9_id": choices["B9"],
                "before": old["id"],
                "b1_same_candidate": int(record["versions"]["B1"] == fixed["text"]),
                "supported": fixed["prediction"]["state"],
                "rank": fixed["prediction"]["rank"],
                "min_proxy": min(fixed["scores"]),
                "substantive": int(fixed["substantive"]),
            }
            aliases = {
                "b0": "B0",
                "b1": "B1",
                "b8": "B8",
                "b9": "B9",
                "corrected": fixed_arm,
            }
            for i in (0, 1):
                for label, a in aliases.items():
                    for m in ("correct", "adopted"):
                        r[f"{label}_{m}{i}"] = raw.get((i, a), {}).get(m, "")
            ten.append(r)
            if name == "natural":
                audit_case(
                    root_dir,
                    doc,
                    reference[k]["hidden"][:2],
                    record,
                    raw,
                    receipts,
                    fixed,
                    cases_out,
                )
    assert not public
    assert dict(counter) == {"scores": 11063, "families": 300}
    write_summary(output, cases_out, report_out, outcomes, tally, ten, counter)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("audit_output", type=Path)
    parser.add_argument("case_output", type=Path)
    parser.add_argument("--public", type=Path)
    args = parser.parse_args()
    audit(args.prior, args.audit_output, args.case_output, args.public)
