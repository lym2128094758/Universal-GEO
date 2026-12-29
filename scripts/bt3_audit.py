"""Replay BT002.2 including failed attempts and prequalification duplicate suppression.

Call against the historical implementation. No hidden questions, answers, or outcome
records are loaded. A1 and A2 contribute only their historical candidate text.
"""

import csv
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from unittest.mock import patch

from geo.studio import bt2_assembly, bt2_engine
from geo.studio.bt2_candidate import normalized
from scripts.bt3_audit_sample import lock

DEFAULT = "DISPLAY_OR_DUPLICATION_UNPROVEN"


def trace(d, external=None, *, studio=False):
    """Observe the actual calls without replacing their results or exception flow."""
    calls = []
    render = bt2_assembly.render_checked
    original = bt2_engine.assemble

    def capture(*args, **kwargs):
        text, proof = render(*args, **kwargs)
        calls[-1]["operation_checks"].append(proof["state"])
        return text, proof

    def logged(source, questions, batch, *args, **kwargs):
        call = {"batch": tuple(batch), "operation_checks": []}
        calls.append(call)
        try:
            result = original(source, questions, batch, *args, **kwargs)
        except (PermissionError, ValueError, KeyError) as exc:
            call["error"] = type(exc).__name__ + ": " + str(exc)
            raise
        call["result"] = result
        return result

    with (
        patch.object(bt2_engine, "assemble", logged),
        patch.object(bt2_assembly, "render_checked", capture),
    ):
        args = d["text"], d["questions"]
        if studio:
            # Replay the historical Studio wrapper, not the current engine.
            body = bt2_engine.preview(
                *args, article_id=d["id"], as_of=date.today().isoformat()
            )
        else:
            body = bt2_engine.preview(*args, article_id=d["id"], external=external)
    return body, calls


def serialized(values):
    return "|".join(map(str, values))


def describe(body, call, position):
    spec = {r["id"]: r for r in body["components"]}
    batch = call["batch"]
    rows = body["candidates"]
    saved = [r for r in rows if tuple(r.get("component_ids", ())) == batch]
    if len(saved) > 1:
        raise ValueError("duplicate component identity")
    result = call.get("result")
    audit = {
        "family": body["facts"]["source_id"],
        "position": position,
        "batch": serialized(batch),
        "component": serialized(spec[k]["component"] for k in batch),
        "mode": serialized(spec[k]["mode"] for k in batch),
        "operation": saved[0]["operation"] if saved else "",
        "error": call.get("error", ""),
        "retained": int(bool(saved)),
    }
    if result is None:
        return audit
    q = result["qualification"]
    proof = result["proof"]
    flags = proof["reasons"]
    step = call["operation_checks"]
    names = {r["id"] for r in saved}
    facts = {r["fact_id"]: r for r in body["facts"]["facts"]}
    outside = [r for r in rows if r["id"] not in names]
    same = [r for r in outside if r["text"] == result["text"]]
    norm = normalized(result["text"])
    equivalent = [r for r in outside if normalized(r["text"]) == norm]
    eligible_twins = [r for r in same if r["eligible"]]
    if not saved and not (q["recommend"] and eligible_twins):
        raise ValueError("unexplained suppression")
    binding = body["query_bindings"]
    rejected = result["gate"] != "PASS" or not result["wp13"]
    no_operation = DEFAULT in flags
    claims = [facts[f] for k in batch for f in spec[k]["evidence"]]
    denied = any(not f["authorization"] for f in claims)
    conflict = bool(step and all(s == "AUTO_PASS" for s in step) and rejected)
    return audit | {
        "level": q["level"],
        "gate": result["gate"],
        "gate_reason": result["gate_reason"],
        "wp13": result["proof"]["stack"][-1]["wp13"],
        "proof": proof["state"],
        "operation_proof": serialized(step) or "NO_CHECK",
        "reasons": serialized(flags),
        "L1": serialized(q["failures"]["L1"]),
        "L2": serialized(q["failures"]["L2"]),
        "L3": serialized(q["failures"]["L3"]),
        "default_branch": int(no_operation),
        "default_only": int(
            no_operation
            and not rejected
            and set(q["failures"]["L3"]) == {"UNPROVED", DEFAULT}
        ),
        "missing_anchor": int(any(not x["spans"] for x in binding)),
        "incomplete_query_proof": int(any(not x["complete_proof"] for x in binding)),
        "unauthorized": int(denied),
        "operation_pass_full_reject": int(conflict),
        "same_text_other_ids": serialized(r["id"] for r in same),
        "same_normalized_other_ids": serialized(r["id"] for r in equivalent),
        "eligible_twins": serialized(r["id"] for r in eligible_twins),
        "suppressed_before_pack": int(not saved),
        "removed_in_dedup": int(
            bool(saved) and q["recommend"] and not saved[0]["rankable"]
        ),
        "identity_error": int(
            bool(saved)
            and (
                saved[0]["candidate"]["candidate_id"] != saved[0]["id"]
                or saved[0]["candidate"]["operation_id"] != saved[0]["operation"]
                or saved[0]["candidate"]["article_id"] != body["facts"]["source_id"]
            )
        ),
        "rankable": int(bool(saved) and saved[0]["rankable"]),
        "restored": int(result["restored"]),
        "original_claims_repeated": int(
            any(
                result["text"].count(f["text"]) > body["original"].count(f["text"])
                for f in claims
            )
        ),
    }


def inspect(d, external=None, *, studio=False):
    body, calls = trace(d, external, studio=studio)
    rows = [describe(body, c, i) for i, c in enumerate(calls, 1)]
    planned = [(e["id"],) for e in body["components"]]
    unique = {}
    for c in body["components"]:
        if c["mode"] in ("qa", "derived"):
            unique.setdefault(tuple(c["ranges"][0]), c["id"])
    if len(unique) >= 2 and all(r["evidence"] for r in body["diagnosis"]):
        planned.append(tuple(list(unique.values())[:2]))
    if [c["batch"] for c in calls] != planned[:22]:
        raise ValueError("batch scheduling changed")
    meta = {
        "family": d["id"],
        "planned": len(planned),
        "attempted": len(calls),
        "slice_loss": max(0, len(planned) - len(calls)),
        "slots": len(body["components"]),
        "same_key": len(body["components"])
        - len({c["id"] for c in body["components"]}),
        **body["dedup"],
        "retained_components": sum(r["retained"] for r in rows),
        "eligible_edits": sum(
            r["rankable"] and r["substantive"] for r in body["candidates"]
        ),
        "selected": body["selected_id"],
    }
    return rows, meta


def dump(path, rows):
    keys = dict.fromkeys(k for row in rows for k in row)
    with path.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run(root, dev, out):
    out.mkdir(parents=True, exist_ok=True)
    docs = json.loads(dev.read_bytes())
    history = []
    families = []
    for d in docs:
        name = d["id"]
        ordinary = json.loads((root / "ordinary" / (name + ".json")).read_bytes())
        external = {
            k: {"text": v.get("text")} for k, v in ordinary.items() if k in {"A1", "A2"}
        }
        rows, meta = inspect(d, external)
        api, alt = inspect(d, studio=True)
        history.extend(rows)
        families.append(
            meta
            | {
                "studio_equal": int(rows == api),
                "studio_selected": alt["selected"],
                "studio_raw": alt["raw"],
                "studio_component_count": alt["retained_components"],
            }
        )
        print(name, meta["raw"], meta["retained_components"], flush=True)
    comp = [r for r in history if r["operation"].startswith("bt2-C")]
    dump(out / "audit-attempts.csv", history)
    dump(out / "audit-321.csv", comp)
    dump(out / "audit-families.csv", families)
    summary = summarize(history, families)
    lock(out / "audit-summary.json", summary)
    print(summary)


def summarize(history, families):
    comp = [r for r in history if r["operation"].startswith("bt2-C")]
    return {
        "version": bt2_engine.VERSION,
        "families": len(families),
        "max_batches": max(f["planned"] for f in families),
        "family_totals": {
            k: sum(f[k] for f in families)
            for k in (
                "planned",
                "attempted",
                "slice_loss",
                "same_key",
                "raw",
                "byte",
                "normalized",
                "retained_components",
                "eligible_edits",
                "studio_equal",
            )
        },
        "errors": dict(Counter(r["error"] for r in history if r["error"])),
        "suppressed": sum(r.get("suppressed_before_pack", 0) for r in history),
        "emitted": dict(Counter(r["operation"] for r in history if r["retained"])),
        "bt2_component_count": len(comp),
        "counts": {
            k: dict(Counter(r[k] for r in comp))
            for k in (
                "mode",
                "level",
                "gate",
                "gate_reason",
                "wp13",
                "proof",
                "operation_proof",
                "reasons",
            )
        },
        "flags": {
            k: sum(bool(r[k]) for r in comp)
            for k in (
                "default_branch",
                "default_only",
                "missing_anchor",
                "incomplete_query_proof",
                "unauthorized",
                "operation_pass_full_reject",
                "same_text_other_ids",
                "same_normalized_other_ids",
                "eligible_twins",
                "removed_in_dedup",
                "identity_error",
                "rankable",
                "restored",
                "original_claims_repeated",
            )
        },
    }


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
