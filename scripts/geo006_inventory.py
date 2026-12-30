"""Reconcile Round 1. Public mode rechecks gate counts; local mode replays private deltas."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from geo.application import unified_competition as first
from geo.experiments.geo006_eligibility import SPLIT, budget_components, eligibility
from geo.studio.bt5_workbench import _check, _vetoes
from scripts.geo001_recount import HUB, OUT, read, require, rows, verify_inputs, write
from scripts.review001_crosscheck import check_history

DEST = OUT.parent / "geo001-round2"
ORDER = (
    "BINDING",
    "OPERATION_VETO",
    "MISSING_PREREQUISITE",
    "MISSING_FACT",
    "EDIT_BUDGET",
    "WHOLE_DOCUMENT_VETO",
)
BLOCKS = {
    "BINDING": "EVIDENCE_BINDING",
    "OPERATION_VETO": "OPERATION_UNPROVEN",
    "MISSING_PREREQUISITE": "PRIOR_REQUIRED",
    "MISSING_FACT": "AUTHORIZATION_MISSING",
    "EDIT_BUDGET": "EDIT_LIMIT",
    "WHOLE_DOCUMENT_VETO": "FULL_DRAFT_VETO",
}


def inventory():
    seed = first.registry()
    previous = {x["operation"]: x for x in rows(OUT / "operation_coverage.csv")}
    build = {x["操作"]: x for x in rows(OUT.parent / "operations-build086.csv")}
    require(
        len(seed.cards) == 18
        and len(seed.operations) == 62
        and set(previous) == set(build) == set(seed.operations),
        "catalog identity",
    )
    parents = []
    operations = []
    for sid, card in sorted(seed.cards.items()):
        d = card["definition"]
        m = card["metadata"]

        def edges(kind, sid=sid):
            return "|".join(
                sorted(
                    e.target if sid == e.source else e.source
                    for e in seed.graph.edges
                    if sid in (e.source, e.target) and e.kind == kind
                )
            )

        def packed(value):
            return json.dumps(
                value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )

        required = [
            {"prior": e.source, "when": e.condition}
            for e in seed.graph.edges
            if e.kind == "REQUIRES" and e.target == sid
        ]
        fact = d["fact_requirements"]
        parents.append(
            {
                "strategy": sid,
                "version": d["version"],
                "name": d["name"],
                "goal": d["mechanism_spec"]["summary"],
                "genres": m["applicable_genres"],
                "intent": m["query_intents"],
                "platform_hypothesis": m["platform_hypothesis"],
                "conditions": packed(d["conditions"]),
                "prior": packed(required),
                "conflicts": edges("CONFLICTS_WITH"),
                "soft_conflicts": edges("SOFT_CONFLICT"),
                "synergy_hypothesis": edges("SYNERGY"),
                "new_facts": int(fact["requires_new_facts"]),
                "fact_types": "|".join(fact["required_fact_types"]),
                "min_source_tier": fact["min_source_tier"],
                "edit_scope": d["execution_program"]["edit_scope"],
                "max_added": m["max_added_chars"],
                "max_edit_ratio": d["hard_constraints"]["max_edit_ratio"],
                "max_shrink_ratio": d["hard_constraints"]["max_shrink_ratio"],
                "uncalibrated_cost": d["model_attributes"]["edit_cost"],
                "risk": "|".join(d["mechanism_spec"]["known_risks"]),
                "prohibited": m["prohibited_edits"],
                "verify": m["verification"],
                "fallback": m["rollback"],
                "executors": sum(
                    int(previous[x]["executor"]) for x in m["operation_ids"]
                ),
                "plain_text_route": (
                    "CONTROL"
                    if sid == "STR_CORE_0018"
                    else "RESEARCH_ADAPTER"
                    if any(
                        previous[x]["adapter"] != "NOT_RUN" for x in m["operation_ids"]
                    )
                    else "NOT_RUN"
                ),
            }
        )
        for code in m["operation_ids"]:
            op = seed.operations[code]
            h = previous[code]
            row = build[code]
            require(
                op.parent_strategy_id == sid == row["策略"] == h["strategy"],
                "parent drift",
            )
            operations.append(
                {
                    "strategy": sid,
                    "operation": code,
                    "version": op.operation_version,
                    "name": op.name,
                    "recipe": op.operation_spec,
                    "trigger": row["触发"],
                    "veto": row["禁用"],
                    "scope": op.target_scope,
                    "evidence": row["证据"],
                    "inputs": "|".join(op.required_inputs),
                    "prerequisites": "|".join(op.preconditions),
                    "risk": op.risk_level,
                    "verify": "|".join(op.validation_rules),
                    "rollback": row["回退"],
                    "registration": op.implementation_status,
                    "route": h["route"],
                    "controlled_result": h["result"],
                    "executor": h["executor"],
                    "old_adapter": h["adapter"],
                    "shadow_mapping": "FOCUS_SEPARATE"
                    if code == "OP_11C"
                    else "UNCHANGED",
                    "prior_competed": h["competed"],
                    "prior_selected": h["selected"],
                }
            )
    require(
        len(operations) == len({o["operation"] for o in operations}) == 62,
        "operation coverage",
    )
    return parents, operations


def safety():
    old = rows(HUB / "safety.csv")
    check_history(old, read(HUB / "safety.json"))
    safe = [r for r in old if r["label"] == "safe"]
    blocked = [r for r in safe if r["after"] == "HARD_BLOCK"]
    require(len(safe) == 1413 and len(blocked) == 165, "baseline safety")
    history = HUB.parent / "core-breakthrough005"
    gates = [
        x
        for x in rows(history / "safety-c02-ablation-ledger.csv")
        if x["arm"] == "historical"
    ]
    reason = rows(history / "safety-c07-risk-ledger.csv")
    excerpts = rows(history / "safety-c07-excerpts.csv")
    risk = {x["id"]: x for x in reason}
    probes = {x["id"]: x for x in gates}
    limited = {x["id"]: x for x in excerpts}
    require(
        len(reason) == len(risk) == len(gates) == len(probes) == len(old)
        and len(limited) == len(excerpts),
        "historical cardinality",
    )
    for r in old:
        x, y = risk[r["id"]], probes[r["id"]]
        require(
            r["mode"] == x["mode"]
            and r["label"] == x["label"] == y["label"]
            and r["before"] == x["state"]
            and x["panel"] == y["panel"]
            and x["save"] == "False",
            "identity or route drift",
        )
    classes = {
        "LEGACY_BLOCK|RELATION_DRIFT": "RELATION_UNPROVED",
        "LEGACY_BLOCK|NO_PROOF": "MISSING_PROOF",
        "FACT_DELETED|UNPROVEN_REWRITE": "CONTENT_OR_SCOPE",
        "RETRACTED_OR_SUPERSEDED": "HISTORICAL_STATUS",
        "LEGACY_BLOCK|SCOPE_OR_STATE": "CONTEXT_UNPROVED",
        "LEGACY_BLOCK|TABLE_BINDING": "TABLE_ALIGNMENT",
    }
    out = []
    for r in blocked:
        k = r["id"]
        original = risk[k]
        failures = [
            field
            for field, value in probes[k].items()
            if value == "0" and field != "complete_gate"
        ]
        if k in limited:
            require(
                limited[k]["label"] == "safe"
                and limited[k]["whole_state"] == "HARD_BLOCK"
                and limited[k]["delivery"] == "DELIVERY_FORBIDDEN",
                "excerpt scope",
            )
        out.append(
            r
            | {
                "panel": original["panel"],
                "legacy_reasons": original["reason"],
                "audit_class": classes[original["reason"]],
                "failed_probes": "|".join(failures),
                "restricted_excerpt": limited[k]["preview_state"]
                if k in limited
                else "NOT_RUN",
                "signal": "POSSIBLE_OVER_REJECTION",
                "adjudication": "UNKNOWN",
                "policy": "UNCHANGED",
            }
        )
    return out


def key(r):
    return r["family"], int(r["ordinal"])


def slot_audit(pool):
    keys = {key(r) for r in pool}
    require(len(pool) == len(keys) == 915, "slots")
    controls = Counter(
        (r["family"], r["method"]) for r in pool if r["method"] in first.CONTROLS
    )
    require(
        controls
        == Counter((f"R{i:03}", m) for i in range(1, 161) for m in first.CONTROLS),
        "arm drift",
    )
    out = []
    for r in pool:
        if r["method"] in first.CONTROLS:
            continue
        blocked = r["gate"] == "HARD_BLOCKED"
        require(
            blocked == (r["score"] == "")
            and (blocked or r["gate"] == "PENDING_REVIEW"),
            "qualification",
        )
        reasons = r["reason"].split("|") if blocked else []
        categories = [v.split(":")[0] for v in reasons]
        require(
            categories == sorted(categories, key=ORDER.index)
            and len(categories) == len(set(categories)),
            "gate order",
        )
        out.append(
            {
                "family": r["family"],
                "ordinal": int(r["ordinal"]),
                "arm_id": "PROPOSAL",
                "method": r["method"],
                "legacy_parent": r["strategy"],
                "legacy_operation": r["operation"],
                "eligible_old": int(not blocked),
                "hard_count": len(reasons),
                "single": reasons[0] if len(reasons) == 1 else "",
                "first_reported": reasons[0] if reasons else "NONE",
                "ordered_reasons": "|".join(reasons),
                "classes": "|".join(BLOCKS[x] for x in categories),
                "proxy_result": r["reason"] or "SELECTED"
                if not blocked
                else "NOT_SCORED",
            }
        )
    require(
        len(out) == 275 and sum(r["eligible_old"] for r in out) == 12, "proposal count"
    )
    return out


def local(panel, receipts, pool):
    """Only read frozen decision inputs and round-one reversible receipts."""
    data = {d["id"]: d for d in verify_inputs(panel)}
    groups = read(receipts)
    index = {key(x): x for x in pool}
    require(
        len(groups) == len(data) == 160 and set(data) == {g["family"] for g in groups},
        "family set",
    )
    detail = []
    budget = []
    for g in groups:
        family = g["family"]
        d = data[family]
        context = first.Context(d["text"], tuple(d["questions"]))
        candidates = [
            first.Candidate.model_validate_json(json.dumps(x)) for x in g["records"]
        ]
        by_id = sorted(candidates, key=lambda x: x.candidate_id)
        require(len(by_id) == len({x.candidate_id for x in by_id}), "unique candidate")
        vetoes = None
        bodies = {}
        for i, x in enumerate(by_id):
            prev = index[family, i]
            t = first.replay(context.source, x)
            require(
                first.replay(t, x, True) == context.source
                and (
                    x.method,
                    x.strategy_id,
                    x.cost,
                    x.verification_status,
                    x.selection_status,
                    x.fallback_reason or "",
                )
                == (
                    prev["method"],
                    prev["strategy"],
                    int(prev["cost"]),
                    prev["gate"],
                    prev["choice"],
                    prev["reason"],
                ),
                "receipt mismatch",
            )
            require(
                ("" if x.score is None else str(x.score)) == prev["score"]
                and "|".join(x.operation_ids) == prev["operation"],
                "score mismatch",
            )
            prop = x.method not in first.CONTROLS
            gate_codes = []
            decision = eligibility(context, x)
            if prop:
                b = budget_components(context, x)
                over = any(b[n] for n in ("char_over", "ratio_over", "paragraph_over"))
                require(over == ("EDIT_BUDGET" in x.preconditions), "budget")
                budget.append(
                    {
                        "family": family,
                        "ordinal": i,
                        "method": x.method,
                        "only_budget": int(x.preconditions == ("EDIT_BUDGET",)),
                        **b,
                    }
                )
                if vetoes is None:
                    vetoes = _vetoes(context.source, list(context.questions))
                full = _check(context.source, t, list(context.questions), vetoes)
                denied = full["state"] != "REVIEW_REQUIRED"
                require(
                    denied == ("WHOLE_DOCUMENT_VETO" in x.preconditions), "gate drift"
                )
                if denied:
                    gate_codes = sorted(
                        {
                            reason
                            if re.fullmatch("[A-Z0-9_]+", reason)
                            else "REDACTED_DETAIL"
                            for reason in full["proof"]["reasons"]
                        }
                    )
                if decision["eligible"]:
                    require(
                        not denied
                        and not over
                        and (x.score is not None or decision["operation"] == SPLIT),
                        "gate bypass",
                    )
            detail.append(
                {
                    "family": family,
                    "ordinal": i,
                    "arm_id": "PROPOSAL" if prop else x.method,
                    "body_class": bodies.setdefault(x.output_digest, len(bodies))
                    if x.generation_status == "SUCCESS"
                    else "UNKNOWN",
                    "eligible_shadow": int(decision["eligible"]),
                    "shadow_operation": decision["operation"],
                    "shadow_reason": decision["reason"],
                    "proof_present": int(bool(decision["proof"])),
                    "full_veto_codes": "|".join(gate_codes),
                }
            )
    return detail, budget


def summarize(pool, detail, budget):
    losses = slot_audit(pool)
    details = {key(x): x for x in detail}
    require(
        len(details) == len(detail) == len(pool)
        and set(details) == {key(x) for x in pool},
        "slot projection",
    )
    proposals = {key(x): x for x in losses}
    require(
        {key(x) for x in budget} == set(proposals) and len(budget) == len(proposals),
        "budget projection",
    )
    budget_keys = {key(x) for x in budget if int(x["only_budget"])}
    require(
        budget_keys == {k for k, x in proposals.items() if x["single"] == "EDIT_BUDGET"}
        and len(budget_keys) == 42,
        "budget subset",
    )
    prices = {key(p): int(p["cost"]) for p in pool}
    for b in budget:
        ck = key(b)
        require(
            int(b["charged"]) == prices[ck]
            and b["method"] == proposals[ck]["method"]
            and int(b["max_chars"]) == 120
            and int(b["max_paragraphs"]) == 6,
            "pricing drift",
        )
        moved = int(b["exact_moved_chars"])
        require(
            (moved > 0 and int(b["once_diagnostic"]) == moved + 2)
            or (not moved and b["once_diagnostic"] == "UNKNOWN"),
            "movement scope",
        )
        require(
            int(b["double_charge_exact"])
            == int(moved > 0 and 2 * moved + 2 == prices[ck]),
            "movement charge",
        )
        require(
            int(b["added"]) + int(b["removed"]) == int(b["charged"])
            and int(b["char_over"]) == int(int(b["charged"]) > int(b["max_chars"]))
            and int(b["ratio_over"]) == int(int(b["charged"]) > int(b["ratio_limit"]))
            and int(b["paragraph_over"])
            == int(int(b["paragraphs"]) > int(b["max_paragraphs"])),
            "cost projection",
        )
        require(
            bool(sum(int(b[x]) for x in ("char_over", "ratio_over", "paragraph_over")))
            == ("EDIT_BUDGET" in proposals[ck]["ordered_reasons"]),
            "budget class",
        )
    grouped = defaultdict(list)
    for p in pool:
        d = details[key(p)]
        if key(p) not in proposals:
            require(
                d["arm_id"] == p["method"] and not int(d["eligible_shadow"]),
                "control drift",
            )
        else:
            x = proposals[key(p)]
            require(
                d["arm_id"] == "PROPOSAL" and d["body_class"] != "UNKNOWN",
                "missing proposal",
            )
            require(
                int(d["eligible_shadow"]) in (0, 1)
                and int(d["proof_present"]) in (0, 1)
                and bool(d["full_veto_codes"])
                == ("WHOLE_DOCUMENT_VETO" in x["ordered_reasons"]),
                "veto projection",
            )
            require(
                d["shadow_operation"]
                == (SPLIT if x["method"] == "FOCUS" else x["legacy_operation"]),
                "mapping drift",
            )
            require(
                bool(int(d["proof_present"]))
                == (d["shadow_reason"] == "SHADOW_EXACT_SPLIT")
                and int(d["eligible_shadow"])
                == int(bool(x["eligible_old"]) or int(d["proof_present"]) == 1),
                "eligibility drift",
            )
            if int(d["eligible_shadow"]) and not x["eligible_old"]:
                require(
                    x["method"] == "FOCUS"
                    and x["single"]
                    == "MISSING_PREREQUISITE:STR_CORE_0009:STR_CORE_0011"
                    and int(d["proof_present"]) == 1
                    and d["shadow_operation"] == SPLIT
                    and not d["full_veto_codes"],
                    "unproved release",
                )
            grouped[p["family"]].append(x | d)
    summary = []
    for k in sorted({x["family"] for x in pool}):
        g = grouped[k]
        old = [x for x in g if x["eligible_old"]]
        summary.append(
            {
                "family": k,
                "proposals": len(g),
                "hard": sum(x["hard_count"] > 0 for x in g),
                "single": sum(x["hard_count"] == 1 for x in g),
                "multiple": sum(x["hard_count"] > 1 for x in g),
                "distinct_bodies": len({x["body_class"] for x in g}),
                "distinct_parents": len({x["legacy_parent"] for x in g}),
                "old_eligible": len(old),
                "old_eligible_bodies": len({x["body_class"] for x in old}),
                "old_eligible_parents": len({x["legacy_parent"] for x in old}),
                "shadow_eligible": sum(int(x["eligible_shadow"]) for x in g),
                "all_blocked_signatures": ";".join(
                    f"{x['ordinal']}={x['ordered_reasons']}"
                    for x in g
                    if x["hard_count"]
                ),
            }
        )
    return losses, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path)
    parser.add_argument("--receipts", type=Path)
    args = parser.parse_args()
    require(
        bool(args.panel) == bool(args.receipts), "supply both private inputs or neither"
    )
    pool = rows(OUT / "pool.csv")
    detail, budget = (
        local(args.panel, args.receipts, pool)
        if args.panel
        else (rows(DEST / "loss_slots.csv"), rows(DEST / "budget_components.csv"))
    )
    losses, summary = summarize(pool, detail, budget)
    parents, ops = inventory()
    project = {
        "loss_slots.csv": detail,
        "budget_components.csv": budget,
        "loss_proposals.csv": losses,
        "loss_families.csv": summary,
        "inventory_strategy.csv": parents,
        "inventory_operation.csv": ops,
        "safety_legacy.csv": safety(),
    }
    if args.panel:
        DEST.mkdir(parents=True, exist_ok=True)
        for name, table in project.items():
            write(DEST / name, table)
    else:
        for name, table in project.items():
            require(
                rows(DEST / name) == [{k: str(v) for k, v in r.items()} for r in table],
                name,
            )
    print(
        "families",
        len(summary),
        "proposals",
        len(losses),
        "old",
        sum(x["old_eligible"] for x in summary),
        "shadow",
        sum(x["shadow_eligible"] for x in summary),
    )


if __name__ == "__main__":
    main()
