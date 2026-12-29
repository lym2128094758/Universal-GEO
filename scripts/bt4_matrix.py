"""BT004 B01. Keep strategy labels, component references and DSL invocation distinct."""

import ast
import csv
import inspect
import json
import re
import runpy
import sys
from collections import Counter, defaultdict
from pathlib import Path

from geo.build_strategy import catalog, execute, fingerprint
from geo.build_strategy.engine import EDIT, rollback
from geo.studio import flow
from geo.studio.bt2_candidate import candidates
from geo.studio.bt2_components import BY_ID
from geo.studio.bt3_engine import choose
from geo.studio.core002_patch import check

ROOT = Path(__file__).resolve().parents[1]


def compact(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def write(directory, key, rows):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ("matrix-" + key + ".csv")).open(
        "w", encoding="utf-8-sig", newline=""
    ) as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def qa_projection(source, r):
    """Independent source-to-output equality, including multi-sentence summaries."""
    rs = r["ranges"]
    qs = r["targets"]
    if not rs or not qs:
        return False
    if len(qs) == 1:
        rs = [(rs[0][0], rs[-1][1])]
    if len(rs) != len(qs):
        return False
    projected = source
    for (a, b), q in reversed(list(zip(rs, qs, strict=True))):
        if not 0 <= a < b <= len(source):
            return False
        projected = (
            projected[:a]
            + "\n\n问："
            + q
            + "\n答："
            + source[a:b]
            + "\n\n"
            + projected[b:]
        )
    return projected == r["text"]


def trace(directory, ops):
    by_strategy = defaultdict(list)
    direct = defaultdict(list)
    references = defaultdict(list)
    ledger = []
    files = sorted(directory.glob("F[0-9][0-9][0-9].json"))
    if len(files) != 200:
        raise ValueError("Incomplete historical panel")
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8-sig"))
        if (
            d["id"] != f.stem
            or fingerprint(d["original"]) != d["source_hash"]
            or d["selector_version"] != "V4-BT003.5"
        ):
            raise ValueError("Stale input")
        rows = d["candidates"]
        valid = {r["id"] for r in candidates(d["original"], rows)}
        rankable = [r for r in rows if r["rankable"]]
        if (
            sorted(r["id"] for r in rankable) != d["rankable"]
            or not set(d["rankable"]) <= valid
        ):
            raise ValueError("Ranking drift")
        if choose(rankable)["id"] != d["selected_id"]:
            raise ValueError("Selection drift")
        for i, r in enumerate(rows):
            z = r["candidate"]
            op = z["operation_id"]
            sid = z["strategy_id"]
            if (
                z["article_id"] != f.stem
                or z["strategy_id"] != r["strategy"]
                or z["operation_id"] != r["operation"]
            ):
                raise ValueError("Identity drift")
            k = f"STR_CORE_{sid:04d}" if sid else "UNASSIGNED"
            component = re.fullmatch(r"bt[23]-(C\d\d)", op)
            ref = BY_ID[component[1]].atom if component else ""
            if ref and ops[ref]["parent_strategy_id"] != k:
                raise ValueError("Component crosswalk drift")
            if op in ops and ops[op]["parent_strategy_id"] != k:
                raise ValueError("Wrong DSL parent")
            selected = r["id"] == d["selected_id"]
            qa = qa_projection(d["original"], r)
            row = {
                "family": f.stem,
                "slot": i,
                "strategy_id": k,
                "operation_id": op,
                "template": z["template_id"],
                "component_reference": ref,
                "exact_dsl_id": int(op in ops),
                "ranked": int(r["rankable"]),
                "selected": int(selected),
                "substantive": int(r["substantive"]),
                "qa_reconstructed": int(qa),
                "same_user_questions": sum(q in d["questions"] for q in r["targets"])
                if qa
                else 0,
                "inserted_questions": len(r["targets"]) if qa else 0,
                "proof": z["proof_status"],
                "article_gate": r["gate"],
                "wp13": z["wp13_status"],
                "delivery": z["delivery_status"],
            }
            ledger.append(row)
            by_strategy[k].append(row)
            if op in ops:
                direct[op].append(row)
            if ref:
                references[ref].append(row)
    return ledger, by_strategy, direct, references


def count(rows, prefix):
    return {
        prefix + "candidates": len(rows),
        prefix + "ranked": sum(x["ranked"] for x in rows),
        prefix + "selected": sum(x["selected"] for x in rows),
        prefix + "families": len({x["family"] for x in rows}),
        prefix + "example": next(
            (x["family"] + "#" + str(x["slot"]) for x in rows if x["selected"]),
            next((x["family"] + "#" + str(x["slot"]) for x in rows), ""),
        ),
    }


def probes(ops):
    example = runpy.run_path(str(ROOT / "tests/unit/test_build_strategy.py"))["example"]
    tree = ast.parse(inspect.getsource(flow.choices))
    codes = {
        n.value
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant)
        and isinstance(n.value, str)
        and re.fullmatch(r"[0-9]{2}[A-Z]", n.value)
    }
    if set(flow.ALLOWED) - codes:
        raise ValueError("Studio route not located")
    results = {}
    for op, meta in ops.items():
        payload = example(op)
        r = execute(op, payload)
        negative = execute(op, payload | {"version": "stale"})
        if (
            negative["reason"] != "DOCUMENT_CHANGED"
            or negative["changed"]
            or negative["text"] != payload["text"]
        ):
            raise ValueError("Negative probe failed")
        if (
            r["status"] == "BLOCKED"
            or r["publish"] != "HOLD_PUBLISH"
            or r["changed"] != (meta["route"] in EDIT)
        ):
            raise ValueError("Controlled case failed: " + op)
        state = why = wp = inverse = frozen = "NA"
        if r["changed"]:
            original = payload["text"]
            inverse = rollback(original, r["text"], r) == original
            a = original.index(payload["target"])
            frozen = execute(op, payload | {"frozen": [[a, a + 1]]})["reason"]
            if not inverse or frozen != "FROZEN_RANGE":
                raise ValueError("Undo or frozen failure")
            state, why, wp = check(
                original, r["text"], [payload["query"]] if payload["query"] else []
            )
        results[op] = {
            "fixture": "test_build_strategy.example(" + op + ")",
            "fixture_source": "synthetic_option_echo"
            if meta["route"] == "CONSTRAINED"
            else "synthetic_program",
            "fixture_status": r["status"],
            "fixture_changed": int(r["changed"]),
            "fixture_rollback": inverse,
            "stale_denial": negative["reason"],
            "frozen_denial": frozen,
            "source_only_check": state,
            "source_only_reason": why,
            "source_only_wp13": wp,
            "studio_route": "FLOW_BODY_DECLARED"
            if op[3:] in flow.ALLOWED
            else "FLOW_DEPENDENCY"
            if op in {"OP_02A", "OP_13A"}
            else "NO_FLOW_BODY_ROUTE",
            "approval": "none_granted",
            "export": "existing document revision only, not this operation",
        }
    return results


def main(root, public=None):
    local = next(root.glob("04_*"))
    registry = catalog()
    ops = {r["operation_id"]: r for r in registry["operations"]}
    raw = json.loads(
        (ROOT / "configs/operations/operations_v1.json").read_text(encoding="utf-8-sig")
    )
    if (
        len(ops) != len(raw)
        or len(ops) != 62
        or any(
            ops[r["operation_id"]]["parent_strategy_id"] != r["parent_strategy_id"]
            or ops[r["operation_id"]]["name"] != r["name"]
            for r in raw
        )
    ):
        raise ValueError("Operation inventory drift")
    old = next((root.parent / "GEO-CORE-BREAKTHROUGH-003").glob("11_*/v5"))
    ledger, strategies, direct, refs = trace(old, ops)
    cases = probes(ops)
    strategy_rows = []
    op_rows = []
    seen = set()
    for card in registry["strategies"]:
        sid = card["strategy_id"]
        keys = card["operation_ids"]
        config = json.loads(
            (ROOT / f"configs/strategies/{sid}.json").read_text(encoding="utf-8-sig")
        )
        d = config["definition"]
        if (
            d["strategy_id"] != sid
            or config["metadata"]["operation_ids"] != keys
            or set(keys)
            != {k for k, v in ops.items() if v["parent_strategy_id"] == sid}
            or set(keys) & seen
        ):
            raise ValueError("Strategy mapping drift")
        seen.update(keys)
        conditions = d["conditions"]
        diag = sorted(
            set(re.findall(r"F_(?:ART|QRY|SYS|CTX)_\d+", compact(conditions)))
        )
        slots = strategies[sid]
        strategy_rows.append(
            {
                "strategy": sid,
                "name": d["name"],
                "definition": d["mechanism_spec"]["summary"],
                "trigger": compact(conditions["applicable_all"]),
                "exclude": compact(conditions["exclusion_any"]),
                "features": compact(diag),
                "facts": compact(d["fact_requirements"]),
                "operations": compact(keys),
                "scope": d["execution_program"]["edit_scope"],
                "executors": compact(sorted({ops[k]["route"] for k in keys})),
                "verifier": "flow.audit_candidate / WP13 (body route only)",
                "body_routes": compact(
                    [
                        k
                        for k in keys
                        if cases[k]["studio_route"] == "FLOW_BODY_DECLARED"
                    ]
                ),
                "synthetic_body_edits": sum(cases[k]["fixture_changed"] for k in keys),
                **count(slots, "v5_label_"),
                "qa_ranked": sum(r["ranked"] and r["qa_reconstructed"] for r in slots),
                "ranked_operation_labels": compact(
                    sorted({r["operation_id"] for r in slots if r["ranked"]})
                ),
                "review": "flow feedback / no approval inferred",
                "export": "stored document only",
                "unranked_gate_counts": compact(
                    Counter(r["article_gate"] for r in slots if not r["ranked"])
                ),
            }
        )
        for k in keys:
            op = ops[k]
            op_rows.append(
                {
                    "operation": k,
                    "strategy": sid,
                    "name": op["name"],
                    "spec": op["operation_spec"],
                    "config_status": op["implementation_status"],
                    "trigger": op["trigger_predicate_expr"],
                    "prohibit": op["prohibit_predicate_expr"],
                    "facts": op["required_fact_source"],
                    "scope": op["target_scope"],
                    "locator": op["locate_method"],
                    "predecessors": compact(op["predecessors"]),
                    "executor": op["route"],
                    "executor_version": op["executor_version"],
                    "compatibility_id": op["compatibility_id"],
                    "verifier_contract": op["post_conditions"],
                    "failures": compact(op["failure_codes"]),
                    **cases[k],
                    **count(direct[k], "v5_exact_id_"),
                    **count(refs[k], "v5_component_ref_"),
                }
            )
    if seen != set(ops) or len(strategy_rows) != 18:
        raise ValueError("Non-exhaustive inventory")
    ranked = [r for r in ledger if r["ranked"] and r["operation_id"] != "noop"]
    summary = {
        "scope": "BT003.5 v5 historical 200 plus separate controlled DSL probes",
        "strategies": len(strategy_rows),
        "operations": len(op_rows),
        "compatibility_ids": len({r["compatibility_id"] for r in op_rows}),
        "fixture_count": len(cases),
        "fixture_changes": sum(r["fixture_changed"] for r in op_rows),
        "source_only_check": Counter(r["source_only_check"] for r in op_rows),
        "studio_declared": Counter(r["studio_route"] for r in op_rows),
        "routes": Counter(r["executor"] for r in op_rows),
        "v5_slots": len(ledger),
        "v5_unassigned": len(strategies["UNASSIGNED"]),
        "v5_exact_dsl_ids": sum(x["exact_dsl_id"] for x in ledger),
        "v5_ranked_edits": len(ranked),
        "v5_ranked_article_families": len({x["family"] for x in ranked}),
        "v5_ranked_strategy_labels": len({x["strategy_id"] for x in ranked}),
        "v5_ranked_operation_labels": len({x["operation_id"] for x in ranked}),
        "v5_selected_edits": sum(x["selected"] for x in ranked),
        "v5_selected_noop": sum(
            x["selected"] for x in ledger if x["operation_id"] == "noop"
        ),
        "qa_reconstructed": sum(x["qa_reconstructed"] for x in ranked),
        "inserted_questions": sum(x["inserted_questions"] for x in ranked),
        "original_user_questions": sum(x["same_user_questions"] for x in ranked),
        "v5_ranked_component_references": sum(
            bool(x["component_reference"]) for x in ranked
        ),
        "production_approval_granted": False,
    }
    for dest in (local, public):
        if dest is None:
            continue
        write(dest, "strategies", strategy_rows)
        write(dest, "operations", op_rows)
        write(dest, "v5-slots", ledger)
        (dest / "matrix-summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf8"
        )
    print(compact(summary))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
