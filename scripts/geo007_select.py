"""GEO-007. Visible-only pool, no answer reader or evaluator in the decision path."""

import argparse
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

from geo.application import unified_competition as old
from geo.experiments import geo007_short as short
from geo.experiments.geo006_scoring import visible_rivals
from geo.studio.bt5_gateway import fingerprint
from scripts.geo001_recount import OUT as R1
from scripts.geo001_recount import ROOT, read, require, rows
from scripts.geo006_audit import R2, material

OUT = R1.parent / "core-research007"
IDS = tuple(f"R{i:03}" for i in range(1, 161))
PLAN = "core007-collection-v1"
SEED = 7120719
LIMIT = 20
UN = "UNKNOWN"
PROTOCOL = OUT / "protocol.json"
RULES = (
    "scripts/geo007_select.py",
    "src/geo/experiments/geo007_short.py",
    "src/geo/experiments/geo006_guard.py",
    "src/geo/experiments/geo006_eligibility.py",
    "src/geo/experiments/geo006_scoring.py",
    "src/geo/application/unified_competition.py",
    "src/geo/application/hybrid_retrieval.py",
    "src/geo/experiments/local_pilot_retrieval.py",
    "src/geo/studio/bt5_workbench.py",
    "src/geo/studio/bt5_safety.py",
    "src/geo/studio/bt5_edits.py",
    "src/geo/studio/bt3_transform.py",
    "src/geo/studio/bt3_context.py",
    "src/geo/studio/bt3_registry.py",
    "src/geo/studio/bt3_engine.py",
    "src/geo/studio/rd3_order.py",
    "src/geo/studio/engine_v1.py",
    "src/geo/studio/engine_v3_lab.py",
    "src/geo/strategies/loader.py",
    "src/geo/strategies/relations.py",
    "src/geo/strategies/operations.py",
    "research/review/evidence-edit001/protocol.json",
    "src/geo/studio/bt4_proof.py",
    "src/geo/studio/bt4_semantics.py",
    "src/geo/studio/core002_patch.py",
    "src/geo/studio/bt4_routing.py",
    "src/geo/studio/bt5_gateway.py",
    "src/geo/studio/review001.py",
    "scripts/bt5_env.py",
    "scripts/bt5_hidden.py",
    "scripts/geo006_audit.py",
    "scripts/geo006_paired.py",
    "scripts/geo001_recount.py",
    "scripts/review001_verify.py",
    "scripts/bt4_slices.py",
    "scripts/bt2_environment.py",
    "configs/strategies/STR_CORE_0001.json",
    "configs/strategies/STR_CORE_0009.json",
    "configs/strategies/STR_CORE_0002.json",
    "configs/strategies/relations_v1.json",
    "research/results/geo001-round1/pool.csv",
    "research/results/geo001-round2/guard.csv",
    "research/results/core-research007/protocol.json",
    "research/results/core-research007/protocol_pins.json",
)
FIELDS = (
    "family",
    "ordinal",
    "route",
    "method",
    "parent",
    "body",
    "generated",
    "old_eligible",
    "bound",
    "replayed",
    "cost",
    "budget",
    "paragraphs",
    "reason",
    "eligible",
    "gain",
    "changed_inputs",
    "coverage",
    "registered_executor",
)
QFIELDS = (
    "family",
    "ordinal",
    "question",
    "bound",
    "pre",
    "post",
    "anchor_pre",
    "anchor_post",
    "changed",
    "core",
    "gain",
    "index_bm25_drop",
    "pre_tokens",
    "post_tokens",
)


def lf(p):
    return list(hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).digest())


def pins():
    names = read(OUT / "protocol_pins.json")
    require(
        set(names)
        == {
            "research/results/core-research007/protocol.json",
            "research/review/core-research007/protocol.md",
        }
        and all(lf(ROOT / n) == h for n, h in names.items()),
        "protocol drift",
    )
    plan = read(PROTOCOL)
    require(
        plan["version"] == PLAN
        and plan["random_seed"] == SEED
        and plan["at_most_families"] == LIMIT
        and plan["attempt_cap"] == 60
        and plan["questions"] == [1, 2],
        "protocol constants",
    )
    return {n: lf(ROOT / n) for n in RULES}


def freeze_bytes(p, data):
    if p.exists():
        require(
            p.read_bytes().replace(b"\r\n", b"\n") == data,
            "frozen difference: " + p.name,
        )
    else:
        with p.open("xb") as f:
            f.write(data)


def emit_json(p, o):
    freeze_bytes(p, (json.dumps(o, ensure_ascii=False, indent=2) + "\n").encode())


def emit_csv(p, items, keys=None):
    from io import StringIO

    stream = StringIO()
    writer = csv.DictWriter(
        stream, fieldnames=keys or list(items[0]), lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(items)
    freeze_bytes(p, stream.getvalue().encode())


def rank_key(row):
    return (
        -int(row["gain"]),
        -int(row["changed_inputs"]),
        -int(row["coverage"]),
        int(row["cost"]),
        row["parent"],
        int(row["ordinal"]),
    )


def pick(group):
    require(all(str(r["eligible"]) in ("0", "1") for r in group), "eligibility flag")
    ready = [r for r in group if int(r["eligible"])]
    result = []
    for r in sorted(ready, key=rank_key):
        require(
            r["route"] in ("RESEARCH", "RECHECK")
            and r["parent"] in (short.LEAD, short.INDEX)
            and r["reason"] == short.REVIEW
            and int(r["generated"]) == int(r["bound"]) == int(r["replayed"]) == 1
            and 0 < int(r["cost"]) <= int(r["budget"]) <= 120
            and 1 <= int(r["paragraphs"]) <= 6
            and r["body"] not in ("B0", UN)
            and str(r["old_eligible"]) == str(int(r["route"] == "RECHECK"))
            and (
                r["route"] != "RESEARCH" or short.KINDS.get(r["method"]) == r["parent"]
            )
            and all(
                0 <= int(r[z]) <= 2 for z in ("gain", "changed_inputs", "coverage")
            ),
            "invalid exposure",
        )
        if len(result) < 2 and all(
            prev["parent"] != r["parent"] and prev["body"] != r["body"]
            for prev in result
        ):
            result.append(r)
    return result


def draw(opportunities):
    keys = sorted(opportunities)
    require(len(keys) == len(set(keys)) and set(keys) <= set(IDS), "sample frame")
    return (
        sorted(random.Random(SEED).sample(keys, LIMIT)) if len(keys) > LIMIT else keys
    )


def stage(group, parent, scope):
    if scope != "OPEN":
        return scope
    candidates = [
        x for x in group if x["parent"] == parent and x["route"] == "RESEARCH"
    ]
    if not candidates:
        return "NO_ALIGNED_STATEMENT" if parent == short.LEAD else "NO_LITERAL_NAME_GAP"
    if any(int(x["eligible"]) for x in candidates):
        return "QUALIFIED"
    if any(x["gain"] != UN for x in candidates):
        return "VISIBLE_VETO"
    return "PROOF_OR_GATE"


def decisions(table):
    by = defaultdict(list)
    for r in table:
        by[r["family"]].append(r)
    require(set(by) == set(IDS), "panel coverage")
    result = []
    for family in IDS:
        group = by[family]
        require(
            [int(x["ordinal"]) for x in group] == list(range(len(group))),
            "missing or repeated offer",
        )
        proposal = [x for x in group if x["route"] != "CONTROL"]
        generated = [x for x in proposal if int(x["generated"])]
        qualified = [x for x in proposal if int(x["eligible"])]
        selected = pick(group)
        (original,) = [x for x in group if x["method"] == "ORIGINAL"]
        require(
            original["body"] == "B0" and original["route"] == "CONTROL",
            "identity absent",
        )
        result.append(
            {
                "family": family,
                "original": int(original["ordinal"]),
                "prior_slots": sum(x["route"] != "RESEARCH" for x in group),
                "prior_qualified": sum(int(x["old_eligible"]) for x in group),
                "generated": len(generated),
                "generated_parents": len({x["parent"] for x in generated}),
                "new_edits": sum(x["route"] == "RESEARCH" for x in group),
                "distinct_edits": len({x["body"] for x in generated}),
                "qualified": len(qualified),
                "parents": len({x["parent"] for x in qualified}),
                "distinct_qualified": len({x["body"] for x in qualified}),
                "visible_gain": sum(int(x["gain"]) > 0 for x in qualified),
                "visible_changed": sum(int(x["changed_inputs"]) > 0 for x in qualified),
                "lead": next(
                    (int(x["ordinal"]) for x in selected if x["parent"] == short.LEAD),
                    UN,
                ),
                "index": next(
                    (int(x["ordinal"]) for x in selected if x["parent"] == short.INDEX),
                    UN,
                ),
                "opportunity": int(len(selected) == 2),
            }
        )
    sample = draw([x["family"] for x in result if x["opportunity"]])
    for row in result:
        row["sampled"] = int(row["family"] in sample)
        row["status"] = (
            "LOCKED"
            if row["sampled"]
            else (
                "UNSAMPLED"
                if row["opportunity"]
                else "NO_CROSS_PARENT_PAIR"
                if row["parents"]
                else "NO_QUALIFIED_EDIT"
            )
        )
    return result, sample


def proposal(v, e, body, prior_denied, rivals):
    witness = short.certify(v, e, body)
    reasons = short.checks(v, witness, body)
    if "".join(body.split()) in prior_denied:
        reasons.append("PRIOR_HARD_VETO")
    features = []
    if not reasons:
        features = short.compare_visible(v, witness, body, rivals)
        reasons.extend(short.visible_reasons(e.parent, features))
    return witness, reasons, features


def compile_family(item, c, items, identity, panel):
    k = item["id"]
    require(
        set(item) == {"id", "text", "questions"}
        and type(item["questions"]) is list
        and len(item["questions"]) == 2
        and item["text"] == c.source
        and tuple(item["questions"]) == c.questions
        and c.chars == 120
        and c.paragraphs == 6
        and c.tokens == 0
        and c.platform == "GE-02"
        and c.definition is None
        and [p for p in panel if p["id"] == k] == [item],
        "visible scope drift",
    )
    s = c.source
    classes = {s: "B0"}
    prior_denied = set()
    reviewed = []
    for i, x in enumerate(items):
        require(x.query_cluster_id == fingerprint(c.questions), "prior question drift")
        t = old.replay(s, x)
        require(old.replay(t, x, True) == s, "inverse drift")
        if x.verification_status == "HARD_BLOCKED" and t != s:
            prior_denied.add("".join(t.split()))
        reviewed.append((x, t))
    stop = old.guard(c)
    v = None if stop else short.Visible.from_panel(item, authorized=True)
    rivals = visible_rivals(c, panel) if v else ()
    suggestions = short.propose(v) if v else ()
    hits = {short.render(s, e): e for e in suggestions}
    table = []
    features = []
    bodies = {}
    bindings = {}

    def emit(route, method, parent, t, reason, cost, prior=0, e=None):
        i = len(table)
        changed = t != s
        body = classes.setdefault(t, "B" + str(len(classes))) if t else UN
        measured = []
        witness = None
        if e is not None:
            witness, blockers, measured = proposal(v, e, t, prior_denied, rivals)
            reason = "|".join(blockers) or short.REVIEW
            cost = witness.cost
            require(e.parent == parent, "parent mismatch")
        ready = reason == short.REVIEW
        require(
            not ready or (witness and changed and len(measured) == 2), "unproved edit"
        )
        table.append(
            {
                "family": k,
                "ordinal": i,
                "route": route,
                "method": method,
                "parent": parent,
                "body": body,
                "generated": int(bool(t) and changed),
                "old_eligible": int(prior),
                "bound": int(witness is not None),
                "replayed": int(bool(t)),
                "cost": cost,
                "budget": witness.budget if witness else UN,
                "paragraphs": witness.paragraphs if witness else UN,
                "reason": reason,
                "eligible": int(ready),
                "gain": sum(q["gain"] == 1 for q in measured) if measured else UN,
                "changed_inputs": sum(q["changed"] for q in measured)
                if measured
                else UN,
                "coverage": sum(q["anchor_post"] == 1 for q in measured)
                if measured
                else UN,
                "registered_executor": 0,
            }
        )
        features.extend({"family": k, "ordinal": i, **q} for q in measured)
        if ready or method == "ORIGINAL":
            bodies[i] = t
            bindings[i] = {
                "version": old.digest(s),
                "questions": fingerprint(c.questions),
                "body": old.digest(t),
                "permission": "REVIEW001_RESEARCH_ONLY",
                "witness": fingerprint(asdict(witness)) if witness else "IDENTITY",
            }

    for i, (x, t) in enumerate(reviewed):
        h = identity[k, i]
        require(
            h["before"] in ("0", "1")
            and h["after"]
            == str(int(x.method not in old.CONTROLS and x.score is not None)),
            "prior gate drift",
        )
        prior = int(h["after"])
        route = "CONTROL" if x.method in old.CONTROLS else "RECHECK"
        e = None
        if route == "CONTROL":
            reason = "IDENTITY" if x.method == "ORIGINAL" else "CONTROL_ONLY"
        elif not prior:
            reason = "PRIOR_BLOCK"
        elif x.strategy_id == short.SUMMARY:
            require(len(s) <= 2500, "inapplicable long summary assumption")
            reason = "LONG_SUMMARY_MIN_LENGTH"
        else:
            require(
                x.strategy_id == short.LEAD
                and x.verification_status == "PENDING_REVIEW",
                "unexpected prior method",
            )
            e = hits.get(t)
            reason = "NO_NEW_SCOPE_PROOF"
        emit(
            route,
            x.method,
            x.strategy_id,
            t if x.generation_status == "SUCCESS" else None,
            reason,
            x.cost,
            prior,
            e,
        )
    for e in suggestions:
        t = short.render(s, e)
        emit("RESEARCH", e.kind, e.parent, t, "", 0, e=e)
    return table, features, bodies, bindings, stop or "OPEN"


def rebuild(panel, receipts):
    # Material validates every public/private identity and both patch directions.
    # It returns visible source/question pairs and no answer table.
    data, groups = material(panel, receipts)
    identity = {(r["family"], int(r["ordinal"])): r for r in rows(R2 / "guard.csv")}
    require(
        len(identity) == 915 and [x["id"] for x in data] == list(IDS), "prior slots"
    )
    table = []
    measures = []
    proofs = {}
    scope = {}
    for item in data:
        k = item["id"]
        c, items = groups[k]
        # Regenerate every strategy edit on the pinned visible text. Neither
        # a past score nor the prior selection can admit a new offer.
        expected = {x.candidate_id: x for x in items if x.method not in old.CONTROLS}
        regenerated = {}
        if not old.guard(c):
            for method, t, reason, vetoes in old.recall_candidates(c):
                if method in old.CONTROLS:
                    continue
                x = old.compile_candidate(c, method, t, reason, vetoes)
                require(x.candidate_id not in regenerated, "duplicate prior generation")
                regenerated[x.candidate_id] = x
        require(expected.keys() == regenerated.keys(), "candidate set changed")
        for key, x in regenerated.items():
            r = expected[key]
            require(
                x.model_copy(
                    update={
                        "selection_status": r.selection_status,
                        "fallback_reason": r.fallback_reason,
                    }
                )
                == r,
                "gate drift",
            )
        offers, detail, bodies, links, status = compile_family(
            item, c, items, identity, data
        )
        proofs[k] = (bodies, links)
        table.extend(offers)
        measures.extend(detail)
        scope[k] = status
    return data, table, measures, proofs, scope


def summary(table, families, sample, scope):
    eligible = [r for r in table if int(r["eligible"])]
    new = [r for r in table if r["route"] == "RESEARCH"]

    def census(group):
        return {
            "rows": len(group),
            "families": len({r["family"] for r in group}),
            "unique_bodies": len({(r["family"], r["body"]) for r in group}),
            "parent": Counter(r["parent"] for r in group),
            "reasons_overlap": Counter(
                z for r in group for z in r["reason"].split("|")
            ),
        }

    return {
        "version": PLAN,
        "families": len(families),
        "scope": Counter(scope.values()),
        "original_slots": sum(x["method"] == "ORIGINAL" for x in table),
        "prior_slots": sum(x["route"] != "RESEARCH" for x in table),
        "old_qualified": census([r for r in table if int(r["old_eligible"])]),
        "short_edits": census(new),
        "qualified": census(eligible),
        "new_qualified": census([r for r in eligible if r["route"] == "RESEARCH"]),
        "lead_stage": Counter(x["lead_stage"] for x in families),
        "index_stage": Counter(x["index_stage"] for x in families),
        "changed_visible_families": sum(
            int(x["visible_changed"]) > 0 for x in families
        ),
        "gained_visible_families": sum(int(x["visible_gain"]) > 0 for x in families),
        "new_cross_parent_generated": sum(
            {x["parent"] for x in new if x["family"] == k} == {short.INDEX, short.LEAD}
            for k in IDS
        ),
        "registered_executions": sum(int(x["registered_executor"]) for x in table),
        "generated_multiple_parents": sum(
            int(x["generated_parents"]) >= 2 for x in families
        ),
        "qualified_families": sum(int(x["qualified"]) > 0 for x in families),
        "qualified_multiple_bodies": sum(
            int(x["distinct_qualified"]) >= 2 for x in families
        ),
        "opportunities": sum(int(x["opportunity"]) for x in families),
        "sample": sample,
        "slots": len(sample) * 3,
        "true_holdout": False,
        "approval": False,
        "delivery": "NOT_RUN",
    }


def projection(table, features, scope):
    fam, sample = decisions(table)
    require(
        list(scope) == list(IDS)
        and set(scope.values()) <= {"OPEN", "PLAN_STOP", "INPUT"},
        "invalid panel scope",
    )
    for r in fam:
        r["scope"] = scope[r["family"]]
        group = [x for x in table if x["family"] == r["family"]]
        require(
            r["scope"] == "OPEN"
            or all(x["route"] != "RESEARCH" and not int(x["eligible"]) for x in group),
            "closed scope offer",
        )
        r["lead_stage"] = stage(group, short.LEAD, r["scope"])
        r["index_stage"] = stage(group, short.INDEX, r["scope"])
    stats = summary(table, fam, sample, scope)
    emit_csv(OUT / "offers.csv", table, FIELDS)
    emit_csv(OUT / "visible.csv", features, QFIELDS)
    emit_csv(OUT / "families.csv", fam)
    emit_json(OUT / "selection.json", stats)
    return fam, stats


def validate():
    require(
        all(
            (OUT / name).is_file()
            for name in (
                "offers.csv",
                "families.csv",
                "visible.csv",
                "selection.json",
                "rules.json",
            )
        ),
        "missing frozen projection",
    )
    expected = pins()
    require(read(OUT / "rules.json") == expected, "frozen rule change")
    table = rows(OUT / "offers.csv")
    detail = rows(OUT / "visible.csv")
    prior = {(r["family"], r["ordinal"]): r for r in rows(R1 / "pool.csv")}
    gate = {(r["family"], r["ordinal"]): r for r in rows(R2 / "guard.csv")}
    require(
        len(prior) == len(gate) == 915
        and set(prior) == set(gate)
        and sum(int(g["after"]) for g in gate.values()) == 12,
        "old cohort",
    )
    coverage = defaultdict(list)
    for d in detail:
        require(tuple(d) == QFIELDS, "visible schema")
        bound = int(d["bound"])
        require(
            bound in (0, 1)
            and d["changed"] in ("0", "1")
            and d["core"] in ("0", "1")
            and (
                d["index_bm25_drop"] in ("0", "1")
                if d["core"] == "1"
                else d["index_bm25_drop"] == UN
            )
            and 0 < int(d["pre_tokens"]) <= 256
            and 0 < int(d["post_tokens"]) <= 256,
            "invalid feature",
        )
        if bound:
            require(
                all(
                    d[n] in ("0", "1")
                    for n in ("pre", "post", "anchor_pre", "anchor_post")
                )
                and int(d["gain"]) == int(d["post"]) - int(d["pre"]),
                "visibility",
            )
        else:
            require(
                all(
                    d[n] == UN
                    for n in ("pre", "post", "anchor_pre", "anchor_post", "gain")
                ),
                "invented binding",
            )
        coverage[d["family"], d["ordinal"]].append(d)
    for r in table:
        k = (r["family"], r["ordinal"])
        require(
            tuple(r) == FIELDS
            and (r["eligible"] == "1") == (r["reason"] == short.REVIEW)
            and r["eligible"] in ("0", "1")
            and r["registered_executor"] == "0"
            and r["route"] in ("RESEARCH", "RECHECK", "CONTROL")
            and all(
                r[n] in ("0", "1")
                for n in ("bound", "replayed", "generated", "old_eligible")
            )
            and (r["generated"] == "1") == (r["body"] not in ("B0", UN))
            and (r["replayed"] == "1") == (r["body"] != UN)
            and (r["bound"] == "1") == (r["budget"] != UN and r["paragraphs"] != UN),
            "offer schema",
        )
        if r["route"] != "RESEARCH":
            h = prior.pop(k)
            g = gate.pop(k)
            require(
                r["method"] == h["method"]
                and r["parent"] == h["strategy"]
                and r["old_eligible"] == g["after"]
                and (r["replayed"] == "1") == (h["generated"] == "SUCCESS")
                and (r["bound"] == "0" or r["old_eligible"] == "1")
                and (r["bound"] == "1" or int(r["cost"]) == int(h["cost"]))
                and (r["route"] == "CONTROL") == (h["method"] in old.CONTROLS)
                and int(r["eligible"]) <= int(r["old_eligible"]),
                "replay identity",
            )
        else:
            require(
                r["parent"] == short.KINDS[r["method"]]
                and r["old_eligible"] == "0"
                and r["bound"] == r["generated"] == r["replayed"] == "1",
                "misclassified adapter",
            )
        info = coverage.pop(k, [])
        if info:
            require(
                [d["question"] for d in info] == ["1", "2"]
                and r["bound"] == "1"
                and any(d["core"] == "1" for d in info)
                and int(r["gain"]) == sum(d["gain"] == "1" for d in info)
                and int(r["coverage"]) == sum(d["anchor_post"] == "1" for d in info)
                and int(r["changed_inputs"]) == sum(int(d["changed"]) for d in info),
                "feature join",
            )
            lost = any(
                d["gain"] == "-1"
                or (d["anchor_pre"], d["anchor_post"]) == ("1", "0")
                or (r["parent"] == short.INDEX and d["index_bm25_drop"] == "1")
                for d in info
            )
            require(lost == (r["eligible"] == "0"), "visible veto")
        else:
            require(
                r["eligible"] == "0"
                and all(r[z] == UN for z in ("gain", "coverage", "changed_inputs")),
                "unknown score",
            )
    require(not prior and not gate and not coverage, "detached inputs")
    fam = rows(OUT / "families.csv")
    scope = {r["family"]: r["scope"] for r in fam}
    _, stats = projection(table, detail, scope)
    require(stats == read(OUT / "selection.json"), "changed summary")
    return stats


def seal(panel, receipts, folder):
    require(
        folder.is_dir() and not folder.resolve().is_relative_to(ROOT),
        "private destination",
    )
    require(read(OUT / "rules.json") == pins(), "unfrozen implementation")
    _, table, features, proofs, scope = rebuild(panel, receipts)
    fam, stats = projection(table, features, scope)
    require(validate() == stats, "public/private mismatch")
    sealed = []
    for f in fam:
        if not f["sampled"]:
            continue
        k = f["family"]
        _, links = proofs[k]
        for slot in ("original", "lead", "index"):
            i = f[slot]
            sealed.append({"family": k, "ordinal": i, "slot": slot, **links[i]})
    record = {
        "plan": PLAN,
        "files": {
            name: lf(OUT / name)
            for name in (
                "protocol.json",
                "rules.json",
                "offers.csv",
                "visible.csv",
                "families.csv",
                "selection.json",
            )
        },
        "panel": list(hashlib.sha256((panel / "input.json").read_bytes()).digest()),
        "receipts": list(hashlib.sha256(receipts.read_bytes()).digest()),
        "cohort": sealed,
        "limit": 60,
    }
    emit_json(folder / "selection.json", record)
    emit_json(
        OUT / "selection_pin.json", {"sealed_bytes": lf(folder / "selection.json")}
    )
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "mode", choices=("rules", "seal", "check"), nargs="?", default="check"
    )
    p.add_argument("paths", type=Path, nargs="*")
    args = p.parse_args()
    if args.mode == "rules":
        emit_json(OUT / "rules.json", pins())
    elif args.mode == "seal":
        print(seal(*args.paths))
    else:
        print(validate())
