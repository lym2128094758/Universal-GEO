"""Supervised fact-bound article generation. Preserve historical candidate records."""

from datetime import date
from statistics import mean

from geo.build_strategy import fingerprint
from geo.studio.bt2_assembly import _fixes
from geo.studio.bt2_candidate import attach, candidates, deduplicate, normalized
from geo.studio.bt2_engine import pool
from geo.studio.bt3_binding import analyze
from geo.studio.bt3_context import veto
from geo.studio.bt3_facts import build
from geo.studio.bt3_generate import catalog, render
from geo.studio.bt3_registry import ComponentVerifierRegistry
from geo.studio.bt3_transform import proof
from geo.studio.core002_patch import check, patch, replay
from geo.studio.engine_v3_guard import spans
from geo.studio.engine_v3_lab import measure
from geo.studio.fix001_eligibility import Scope, evaluate
from geo.studio.mvp_api import conflicts
from geo.studio.rd3_order import sequence_review

VERSION = "V4-BT003.5"


def combine(items):
    if len(items) == 1:
        return items[0]
    if any(it["template"] not in ("BIND", "INDEX", "COMPOSE") for it in items):
        raise ValueError("INCOMPATIBLE_COMPONENTS")
    pairs = sorted(
        (r, q)
        for it in items
        for r, q in zip(it["ranges"], it["questions"], strict=True)
    )
    if len({r for r, q in pairs}) != len(pairs) or len({q for r, q in pairs}) != len(
        pairs
    ):
        raise ValueError("DUPLICATE_OR_OVERLAPPING_COMPONENTS")
    return items[0] | {
        "id": "combo-" + "-".join(it["id"] for it in items),
        "component": "COMPOSE",
        "label": "组合问答",
        "template": "COMPOSE",
        "ranges": [r for r, q in pairs],
        "questions": [q for r, q in pairs],
        "parent": 12,
    }


def assemble(source, base, items, grants, registry, article_id):
    edit = combine(items)
    qs = base["questions"]
    targets = edit["questions"]
    rr = edit["ranges"]
    text = render(source, edit)
    program = proof(source, text, edit["template"], rr, targets)
    log = []
    reasons = []
    for it in items:
        code = it["component"]
        state, why = registry.inspect(
            source, code, it["ranges"], it["questions"], qs, grants
        )
        log.append(
            {
                "component": code,
                "version": registry.rules[code].version,
                "state": state,
                "reason": why,
            }
        )
        if state != "AUTO_PASS":
            reasons.append(why)
    if conflicts(source):
        reasons.append("SOURCE_CONFLICT")
    if sequence_review(source, text):
        reasons.append("ORDER_SIGNAL")
    if len(text) - len(source) > max(100, len(source) * 0.30):
        reasons.append("EXCESS_GROWTH")
    if text == source:
        reasons.append("IDENTITY")
    if any(
        f["review_state"] in ("expired", "conflict") and tuple(f["source_span"]) in rr
        for f in base["facts"]["facts"]
    ):
        reasons.append("EXPIRED_OR_CONFLICT")
    gate, why, wp = check(source, text, list(dict.fromkeys([*qs, *targets])))
    if gate != "PASS" or wp != "PASS":
        reasons.append(why)
    state = "REVIEW_REQUIRED" if reasons else "AUTO_PASS"
    if (
        gate == "BLOCK"
        or wp == "BLOCKED"
        or any(x["state"] == "HARD_BLOCK" for x in log)
    ):
        state = "HARD_BLOCK"
    a, b, delta = _fixes(source, text)
    event = patch(
        source,
        a,
        b,
        delta,
        "QUESTION_ANSWER" if targets else "EXTRACTIVE_SUMMARY",
        "verified source program",
    )
    restored = (
        replay(source, event) == text and replay(text, event, undo=True) == source
    )
    cost = max(0, len(text) - len(source)) / len(source)
    anchors = [d["evidence"] for d in base["diagnosis"]]
    qual = evaluate(
        source,
        text,
        Scope(fingerprint(source), True, True, True, bool(base["blocked"])),
        evidence=True,
        replayed=restored,
        gate=gate,
        wp=wp == "PASS",
        proof=state,
        anchors=all(anchors),
        cost=cost,
        issues=reasons,
    )
    metrics = measure(text, qs, anchors)
    scores = [
        m["value"] - d["baseline"]
        for m, d in zip(metrics, base["diagnosis"], strict=True)
    ]
    data = {
        "id": edit["id"],
        "operation": "bt3-" + edit["component"],
        "strategy": edit["parent"],
        "name": edit["label"],
        "qualification": qual,
        "proof": {
            "state": state,
            "operation_version": VERSION,
            "reasons": reasons,
            "rules": log,
            "program": program,
            "stack": [{"patch": event, "ranges": rr, "targets": program["targets"]}],
        },
        "text": text,
        "ranges": rr,
        "targets": targets,
        "search": metrics,
        "scores": scores,
        "gate": gate,
        "gate_reason": why,
        "wp13": wp == "PASS",
        "risk": state,
        "restored": restored,
        "cost": cost,
        "authorized_for_save": False,
        "instruction": edit["instruction"],
        "component_ids": [it["id"] for it in items],
        "method": edit["generation"],
        "eligible": qual["recommend"],
        "substantive": bool(
            targets or edit["template"] in ("MOVE", "TABLE", "COMPRESS")
        ),
        "short_answer": len(targets) == 1,
        "derived_question": next((q for q in targets if q not in qs), None),
    }
    keys = [f"{x}:{y}" for x, y in rr]
    facts = [
        f["fact_id"]
        for f in base["relations"]["facts"]
        if tuple(f["source_span"]) in rr
    ]
    return attach(
        article_id,
        source,
        data,
        generator=VERSION,
        template=edit["template"],
        evidence=keys,
        facts=facts,
        targets=program["targets"],
        edit_type=edit["template"],
        semantic=fingerprint(repr((rr, targets, program["targets"]))),
    )


def choose(rows):
    def score(r):
        if r["id"] == "noop":
            return 0
        coverage = sum(any(e["coverage"] for e in z["engines"]) for z in r["search"])
        base = sum(any(e["coverage"] for e in z["engines"]) for z in rows[0]["search"])
        return (
            mean(r["scores"])
            + 0.15 * min(r["scores"])
            + 0.1 * (coverage - base)
            - 0.04 * r["cost"]
        )

    def priority(row):
        utility = score(row)
        if utility <= 0 or row["id"] == "noop":
            return (0, 0, 0, 0)
        # At identical retrieval outcomes prefer more distinct evidence destinations,
        # then fewer inserted characters. Never use the hidden answer as a tie break.
        return (
            1,
            utility + 0.04 * row["cost"],
            len(set(map(tuple, row["ranges"]))),
            -row["cost"],
        )

    return max((r for r in rows if r["id"] == "noop" or r["substantive"]), key=priority)


def preview(
    source,
    questions,
    *,
    article_id="preview",
    frozen=(),
    extra=None,
    components=(),
    external=None,
    as_of=None,
):
    as_of = as_of or date.today().isoformat()
    old = [key for key in components if "-V" not in key]
    if old and len(old) != len(components):
        raise ValueError("INCOMPATIBLE_PROGRAM_VERSIONS")
    legacy_attempts = []
    base = pool(
        source,
        questions,
        article_id=article_id,
        frozen=frozen,
        extra=extra,
        external=external,
        components=old,
        as_of=as_of,
        audit=legacy_attempts,
    )
    grants = [] if frozen or base["blocked"] else spans(source)
    graph = build(source, article_id, authorized_spans=grants)
    base["relations"] = graph
    binding = analyze(source, base["questions"], graph)
    base["semantic_bindings"] = binding
    edits = catalog(source, base["questions"], grants)
    lookup = {it["id"]: it for it in edits}
    if components and not old and not all(k in lookup for k in components):
        raise PermissionError("UNAVAILABLE_COMPONENT")
    if len(components) > 3 or len(components) != len(set(components)):
        raise ValueError("COMPONENT_COUNT")
    batches = (
        []
        if old
        else [[lookup[k] for k in components]]
        if components
        else [[e] for e in edits]
    )
    attempts = []
    registry = ComponentVerifierRegistry()
    for items in batches:
        ids = [x["id"] for x in items]
        try:
            row = assemble(source, base, items, grants, registry, article_id)
        except (PermissionError, ValueError, KeyError) as exc:
            attempts.append(
                {
                    "ids": ids,
                    "state": "REVIEW_REQUIRED"
                    if str(exc)
                    in {"CROSS_SCOPE", "AMBIGUOUS_ORIGIN", "OPEN_COMPRESSION"}
                    else "ERROR",
                    "reason": f"{type(exc).__name__}: {exc}",
                }
            )
            if components:
                raise
        else:
            attempts.append(
                {
                    "ids": ids,
                    "state": row["proof"]["state"],
                    "reason": row["proof"]["reasons"],
                }
            )
            base["candidates"].append(row)
    rows = base["candidates"]
    veto(source, rows)
    qualified = list(candidates(source, rows))
    # A question reworded around the very same sentence has one editorial purpose.
    ranked = []
    purposes = set()
    for r in deduplicate(qualified):
        if r["operation"] == "E06" or r["operation"] in (
            "bt3-C01",
            "bt3-C04",
            "bt3-C12",
        ):
            role = tuple(q for q in r["targets"] if q in base["questions"])
            key = (tuple(map(tuple, r["ranges"])), role)
            if key in purposes:
                continue
            purposes.add(key)
        ranked.append(r)
    valid = {r["id"] for r in ranked}
    for r in rows:
        r["rankable"] = r["id"] in valid
    winner = choose(ranked) if ranked and ranked[0]["id"] == "noop" else rows[0]
    base.update(
        selector_version=VERSION,
        components=edits + base["components"],
        attempts=attempts,
        legacy_attempts=legacy_attempts,
        rankable=sorted(valid),
        selected_id=winner["id"],
        reason="以可见题的平均与最差收益、完整证据覆盖及编辑成本选稿，需人工核对。"
        if winner["id"] != "noop"
        else "现有证据不足以优先修改，保留原稿。",
        dedup={
            "raw": len(rows),
            "byte": len({r["text"] for r in rows}),
            "normalized": len({normalized(r["text"]) for r in rows}),
            "qualified": len(qualified),
            "rankable": len(valid),
        },
    )
    return base
