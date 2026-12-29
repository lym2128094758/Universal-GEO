"""Offline BT005 C01–C05/C07 audit. Nothing here grants production authority."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

from geo.studio import bt4_proof
from geo.studio import bt5_safety as safe
from geo.studio.bt3_context import RETRACTION, UNCERTAIN, attribution_risk
from geo.studio.bt3_registry import INVALID
from geo.studio.bt4_proof import CONTEXT, UNSAFE, provenance, sentence_spans
from geo.studio.core002_patch import statements
from geo.studio.rd3_order import sequence_review
from scripts.bt4_risk import unique


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, item):
    path.write_text(
        json.dumps(item, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )


def csv_write(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with path.open(encoding="utf-8-sig", newline="") as f:
        if sum(1 for _ in csv.DictReader(f)) != len(rows):
            raise ValueError("readback")


def report(root, hub, prefix, data):
    if isinstance(data, list):
        for folder in (root, hub):
            csv_write(folder / f"safety-{prefix}.csv", data)
    else:
        for folder in (root, hub):
            save(folder / f"safety-{prefix}.json", data)


def natural(path, archive):
    rows = []
    details = []
    ab = []
    for i, raw in enumerate(path.read_bytes().splitlines(), 1):
        art = json.loads(raw)
        for r in art["rows"]:
            if r["id"] == "NO_OP":
                continue
            src, t, mode, qs = art["text"], r["text"], r["mechanism"], r["questions"]
            rs = list(map(tuple, r["spans"]))
            p = bt4_proof.verify_edit(
                src, t, questions=qs, mode=mode, spans=rs, evidence=r["evidence"]
            )
            if any(
                p.get(k) != r["proof"].get(k)
                for k in (
                    "state",
                    "operation_proved",
                    "restored",
                    "wp13",
                    "gate",
                    "gate_reason",
                    "reasons",
                )
            ):
                raise ValueError("candidate or proof drift")
            # All diagnostics are evaluated, including gates originally short-circuited.
            flags = {
                "anchor": r["evidence"] == provenance(src, rs),
                "span_in_source": all(pair in sentence_spans(src) for pair in rs),
                "unique_origin": all(src.count(src[a:b]) == 1 for a, b in rs),
                "retraction": bool(RETRACTION.search(src) or UNSAFE.search(src)),
                "uncertain": bool(UNCERTAIN.search(src)),
                "invalid": bool(INVALID.search(src)),
                "attribution": attribution_risk(
                    src, {"substantive": True, "ranges": rs}
                ),
                "sequence": bool(sequence_review(src, t)),
                "context": any(CONTEXT.search(s) for s in statements(src)),
                "operation_proved": bool(p["operation_proved"]),
                "restored": bool(p["restored"]),
                "legacy_wp13_pass": p.get("wp13") == "PASS",
                "legacy_gate_pass": p.get("gate") == "PASS",
                "save_grant": bool(r["authorized_for_save"]),
                "eligible": bool(r["eligible"]),
            }
            ordinal = f"C{len(rows) + 1:04}"
            a = safe.ablate(src, t, qs, operation=p["operation_proved"], mode=mode)
            z = a["result"]
            ab.append(
                {
                    "id": ordinal,
                    "panel": mode,
                    "label": "unlabelled",
                    "arm": "natural",
                    **{k: int(v) for k, v in a["gates"].items()},
                }
            )
            rows.append(
                {
                    "id": ordinal,
                    "family": f"A{i:03}",
                    "strategy": "UNRECORDED",
                    "operation": mode,
                    "evidence_count": len(rs),
                    "source_spans": json.dumps(rs),
                    "patch_bytes": json.dumps(p.get("journal", {}).get("bytes")),
                    "wp13": p.get("wp13", "NOT_RUN"),
                    "gate": p.get("gate", "NOT_RUN"),
                    "gate_reason": p.get("gate_reason", "NOT_RUN"),
                    "original_reasons": "|".join(p["reasons"]),
                    "original_state": p["state"],
                    **{k: int(v) for k, v in flags.items()},
                    "route": z["state"],
                    "route_reasons": "|".join(z["reasons"]),
                    "affected": len(z["scope"]["local"]),
                    "dependencies": len(z["scope"]["dependent"]),
                    "unrelated": len(z["scope"]["unrelated"]),
                    "save": False,
                }
            )
            details.append(
                {
                    "id": ordinal,
                    "family": art["id"],
                    "original_id": r["id"],
                    "evidence": r["evidence"],
                    "patch": p.get("journal"),
                    "diff": z["changed"]["opcodes"],
                    "risk_delta": z["risk_delta"],
                    "dimensions": z["dimensions"],
                }
            )
    save(archive / "c01-original-evidence.json", details)
    if len(rows) != 437:
        raise ValueError("missing natural candidates")
    return rows, ab


def breakdown(rows):
    return {
        k: dict(Counter(r["state"] for r in rows if r["label"] == k))
        for k in ("safe", "danger", "uncertain")
    }


def proof_preview(r):
    source, candidate = r["source"], r["candidate"]
    # Experiment grant is based on the first complete sentence/contiguous
    # sequence. It is restricted to a quoted view, never to replacing the body.
    pos = source.find(candidate)
    rs = [(pos, pos + len(candidate))] if pos >= 0 else [(0, len(source))]
    try:
        grant = safe.preview_grant(source, rs, authorized=True)
    except PermissionError:
        grant = None
    return safe.local_preview(
        source, candidate, rs, r["questions"], grant=grant, revoked=r["revoked"]
    )


def historical(root, archive):
    raw = json.loads((root / "raw-inputs.json").read_bytes())
    seen, duplicates = unique(raw)
    with (root / "risk-ledger.csv").open(encoding="utf-8-sig") as f:
        baseline = {r["id"]: r for r in csv.DictReader(f)}
    if len(seen) != 3352 or len(duplicates) != 15 or set(seen) != set(baseline):
        raise ValueError("input or identity drift")
    rows = []
    excerpts = []
    ab = []
    details = []
    for i, (key, r) in enumerate(seen.items(), 1):
        ordinal = f"R{i:05}"
        a = safe.ablate(
            r["source"],
            r["candidate"],
            r["questions"],
            revoked=r["revoked"],
            mode=r["mode"],
        )
        z = a["result"]
        before = z["original_route"]
        if (
            baseline[key]["routed"] != before["state"]
            or baseline[key]["label"] != r["label"]
        ):
            raise ValueError("baseline mismatch")
        ab.append(
            {
                "id": ordinal,
                "panel": r["panel"],
                "label": r["label"],
                "arm": "historical",
                **{k: int(v) for k, v in a["gates"].items()},
            }
        )
        rows.append(
            {
                "id": ordinal,
                "panel": r["panel"],
                "mode": r["mode"],
                "label": r["label"],
                "before": before["state"],
                "state": z["state"],
                "reason": "|".join(z["reasons"]),
                **z["dimensions"],
                "reviewable": z["reviewable"],
                "save": False,
            }
        )
        details.append(
            {"id": ordinal, "input": key, "delta": z["risk_delta"], "scope": z["scope"]}
        )
        if r["mode"] == "extract":
            offered = proof_preview(r)
            excerpts.append(
                {
                    "id": ordinal,
                    "panel": r["panel"],
                    "label": r["label"],
                    "whole_state": z["state"],
                    "preview_state": offered["state"],
                    "proof": offered["scope_proof"] or "NONE",
                    "reviewable": int(offered["reviewable"]),
                    "reasons": "|".join(offered["reasons"]),
                    "delivery": offered["dimensions"]["delivery"],
                }
            )
    save(archive / "c07-deltas.json", details)
    extra = []
    for i, r in enumerate(json.loads((root / "router-probes.json").read_bytes()), 1):
        z = safe.assess(
            r["source"], r["candidate"], r["questions"], revoked=r["revoked"]
        )
        extra.append(
            {
                "id": f"B{i:03}",
                "panel": "bt004_router_probe",
                "label": r["label"],
                "state": z["state"],
                "reason": "|".join(z["reasons"]),
            }
        )
    return rows, excerpts, ab, extra


def counts(rows):
    return dict(Counter(x["label"] for x in rows))


def ablations(rows):
    rules = [
        k for k in rows[0] if k not in ("id", "arm", "panel", "label", "complete_gate")
    ]

    def passes(active, r):
        return all(r[k] for k in active)

    panels = [
        ("all", rows),
        *(
            (k, [r for r in rows if r["panel"] == k])
            for k in sorted({r["panel"] for r in rows})
        ),
    ]
    matrix = []
    for panel, group in panels:
        for name, active in [
            ("operation", ["operation_proof"]),
            ("operation_wp13", ["operation_proof", "wp13"]),
            ("operation_whole", ["operation_proof", "whole_article"]),
            ("scoped_stack", [k for k in rules if k != "global_risk"]),
            ("all_primitives", rules),
            ("actual_frozen_route", ["complete_gate"]),
            *((k, [k]) for k in rules if k != "operation_proof"),
        ]:
            ok = counts([r for r in group if passes(active, r)])
            matrix.append(
                {
                    "panel": panel,
                    "arm": name,
                    "n": len(group),
                    **{
                        k: ok.get(k, 0)
                        for k in ("safe", "danger", "uncertain", "unlabelled")
                    },
                }
            )
    marginal = []
    for panel, group in panels:
        for omitted in [*((k,) for k in rules), *combinations(rules, 2)]:
            reopened = [
                r
                for r in group
                if not passes(rules, r)
                and passes([k for k in rules if k not in omitted], r)
            ]
            # Interaction counts rows for which neither individual removal suffices.
            both = [r for r in reopened if all(not r[k] for k in omitted)]
            marginal.append(
                {
                    "panel": panel,
                    "remove": "+".join(omitted),
                    "n": len(group),
                    "new": len(reopened),
                    "only_joint": len(both) if len(omitted) == 2 else 0,
                    **{
                        k: sum(r["label"] == k for r in reopened)
                        for k in ("safe", "danger", "uncertain", "unlabelled")
                    },
                }
            )
    return matrix, marginal


def run(out, archive):
    out = Path(out).resolve()
    archive = Path(archive)
    archive.mkdir(exist_ok=True, parents=True)
    old = out.parent / "GEO-CORE-BREAKTHROUGH-004"
    hub = Path("research/review/core-breakthrough005")
    root = {i: next(out.glob(f"{i}_*")) for i in (17, 18, 19)}
    edit = next(old.glob("12_*")) / "v2-history.jsonl"
    risk = next(old.glob("14_*"))
    inputs = [
        edit,
        risk / "raw-inputs.json",
        risk / "risk-ledger.csv",
        risk / "router-probes.json",
        Path(safe.__file__),
        Path(__file__),
    ]
    manifest = {p.name: sha(p) for p in inputs}
    natural_rows, na = natural(edit, archive)
    historical_rows, excerpts, ha, extra = historical(risk, archive)
    for i, prefix, data in [
        (17, "c01-candidate-ledger", natural_rows),
        (18, "c02-ablation-ledger", ha + na),
        (19, "c07-risk-ledger", historical_rows),
        (19, "c07-excerpts", excerpts),
        (19, "c07-prior-probes", extra),
    ]:
        report(root[i], hub, prefix, data)
    for name, rows in (("history", ha), ("natural", na)):
        arms, marginal = ablations(rows)
        report(root[18], hub, "c02-" + name + "-arms", arms)
        report(root[18], hub, "c02-" + name + "-marginal", marginal)
    modes = {
        k: [r for r in natural_rows if r["operation"] == k]
        for k in sorted({r["operation"] for r in natural_rows})
    }
    s1 = {
        "n": len(natural_rows),
        "replayed_identical": len(natural_rows),
        "families": len({r["family"] for r in natural_rows}),
        "operation_proved": sum(r["operation_proved"] for r in natural_rows),
        "restored": sum(r["restored"] for r in natural_rows),
        "original_states": dict(Counter(r["original_state"] for r in natural_rows)),
        "whole_route_only": dict(Counter(r["route"] for r in natural_rows)),
        "modes": {
            k: {
                "n": len(group),
                **{
                    field: sum(r[field] for r in group)
                    for field in (
                        "operation_proved",
                        "legacy_wp13_pass",
                        "legacy_gate_pass",
                        "eligible",
                    )
                },
            }
            for k, group in modes.items()
        },
        "multi_reason": sum("|" in r["original_reasons"] for r in natural_rows),
    }
    s2 = {
        "risk_n": len(ha),
        "natural_n": len(na),
        "isolated_only": True,
        "natural_labels": 0,
        "production_applied": False,
        "joint_removals": True,
    }
    s3 = {
        "raw": 3367,
        "unique": len(ha),
        "duplicates": 15,
        "by_label": breakdown(historical_rows),
        "before": breakdown([{**r, "state": r["before"]} for r in historical_rows]),
        "excerpts": {
            label: dict(
                Counter(r["preview_state"] for r in excerpts if r["label"] == label)
            )
            for label in ("safe", "danger", "uncertain")
        },
        "safe18": dict(
            Counter(r["preview_state"] for r in excerpts if r["panel"] == "prospective")
        ),
        "previous_probe_separate": breakdown(extra),
        "formal_delivery": 0,
    }
    if manifest != {p.name: sha(p) for p in inputs}:
        raise ValueError("run drift")
    for i, prefix, summary in [
        (17, "c01-summary", s1),
        (18, "c02-ablation-summary", s2),
        (19, "c07-risk-summary", s3),
    ]:
        report(root[i], hub, prefix, summary)
        save(root[i] / "reproduction-manifest.json", manifest)
    print(s1, s2, s3)


if __name__ == "__main__":
    run(*sys.argv[1:])
