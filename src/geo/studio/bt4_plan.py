"""Bounded search over real, byte-replayable article states. Never grants publication."""

import re
from collections import Counter
from difflib import unified_diff
from statistics import mean

from geo.build_strategy import fingerprint

from .bt4_edits import generate
from .bt4_proof import current_graph, trusted_graph, verify_edit
from .core002_patch import check, replay
from .engine_v3_lab import measure


def _key(t):
    return fingerprint(re.sub(r"\s+", "", t))


def _anchors(t, g):
    return [
        [t[a:b] for a, b in b["minimal_evidence"]]
        if b["status"] == "FULLY_SUPPORTED" and b["complete_proof"]
        else []
        for b in g["bindings"]
    ]


def _scores(t, qs, anchors):
    """Fixed evidence, two local retrieval proxies, and answer navigation. No labels."""
    items = [(q, x) for q, spans in zip(qs, anchors, strict=True) for x in spans]
    observed = (
        iter(measure(t, [q for q, x in items], [x for q, x in items]))
        if items
        else iter(())
    )
    scores = []
    for q, spans in zip(qs, anchors, strict=True):
        values = [next(observed) for _ in spans]
        # Never average away a missing necessary fact. Unproven questions get zero.
        visible = min((v["value"] for v in values), default=0.0)
        direct = int(len(spans) == 1 and "问：" + q + "\n答：" + spans[0] in t)
        offset = max((t.find(x) + len(x) for x in spans), default=0)
        early = 1 / (1 + offset / 256) if spans else 0
        scores.append(
            {
                "query": q,
                "retrieval": values,
                "direct": direct,
                "value": 0.8 * visible + 0.1 * direct + 0.1 * early,
            }
        )
    return scores


def _objective(scores, base, spent):
    diffs = [r["value"] - b["value"] for r, b in zip(scores, base, strict=True)]
    return (mean(diffs) if diffs else 0) + 0.5 * min([0, *diffs]) - 0.002 * spent


def _checkpoint(t, history, remaining, g):
    return {
        "document_version": fingerprint(t),
        "remaining": remaining,
        "authorization": "RESEARCH_ONLY",
        "questions": [
            {
                "question": b["question"],
                "status": b["status"],
                "minimal_evidence": b["minimal_evidence"],
            }
            for b in g["bindings"]
        ],
        "facts": len(g["facts"]),
        "selected_ids": [h["candidate_id"] for h in history],
    }


def _proof_projection(t, history):
    """Remove only the exact QA wrappers introduced by this verified path."""
    for step in reversed(history):
        if step["mechanism"] != "direct_answer":
            continue
        item = step["evidence"][0]["text"]
        marker = "\n\n问：" + step["questions"][0] + "\n答：" + item + "\n\n"
        if t.count(marker) != 1:
            return None
        t = t.replace(marker, item, 1)
    return t


def plan(
    source,
    questions=(),
    analysis=None,
    *,
    rounds=3,
    budget=3,
    frozen=(),
    strategy="greedy",
    beam_width=3,
    exact_limit=100,
):
    if not isinstance(source, str) or not source.strip():
        raise ValueError("SOURCE_REQUIRED")
    if (
        any(type(x) is not int for x in (rounds, budget, beam_width, exact_limit))
        or not 0 <= rounds <= 10
        or budget < 0
        or beam_width < 1
        or exact_limit < 1
    ):
        raise ValueError("INVALID_LIMIT")
    if strategy not in {"greedy", "rolling", "beam", "exact", "single", "fixed_answer"}:
        raise ValueError("INVALID_STRATEGY")
    qs = list(dict.fromkeys(questions))
    max_steps = min(budget, rounds, 1 if strategy in {"fixed_answer", "single"} else 10)
    blocked = Counter()
    traces = []
    attempts = 0
    capped = False

    def parse(t):
        default = current_graph(t, qs)
        observed = (
            analysis(t, qs)
            if callable(analysis)
            else (analysis if t == source and analysis is not None else default)
        )
        if (
            not trusted_graph(t, observed)
            or not trusted_graph(t, default)
            or observed.get("bindings") != default["bindings"]
        ):
            return None
        return default

    origin = parse(source) if not frozen else None
    if origin is None:
        blocked["FROZEN_OR_STALE"] = 1
        max_steps = 0
    anchors = _anchors(source, origin) if origin else [[] for _ in qs]
    base = _scores(source, qs, anchors)
    initial = (source, [], frozenset({_key(source)}), 0.0, origin)
    best = initial

    def rank(st):
        return st[3], -len(st[1])

    def expand(st):
        nonlocal attempts, capped
        t, h, seen, _, g = st
        if len(h) >= max_steps:
            return []
        # Recheck an external grant immediately before another edit, including lookahead.
        if callable(analysis) and parse(t) is None:
            blocked["GRANT_CHANGED"] += 1
            return []
        rows = generate(t, qs, g, frozen=frozen)
        children = []
        for r in rows[1:]:
            if strategy == "fixed_answer" and r["mechanism"] != "direct_answer":
                continue
            if not r["eligible"] or not r["restored"] or r["state"] != "AUTO_PASS":
                blocked[r["state"]] += 1
                continue
            if attempts >= exact_limit:
                capped = True
                break
            attempts += 1
            u = r["text"]
            if _key(u) in seen:
                blocked["CYCLE"] += 1
                continue
            proof = verify_edit(
                t,
                u,
                mode=r["mechanism"],
                spans=r["spans"],
                questions=r["questions"],
                evidence=r["evidence"],
            )
            if (
                proof["state"] != "AUTO_PASS"
                or replay(u, proof["journal"], undo=True) != t
            ):
                blocked["STEP_PROOF"] += 1
                continue
            step = {
                "number": len(h) + 1,
                "source": t,
                "text": u,
                "candidate_id": r["id"],
                "mechanism": r["mechanism"],
                "questions": r["questions"],
                "evidence": r["evidence"],
                "proof": proof,
                "state": proof["state"],
                "reasons": proof["reasons"],
                "budget": budget - len(h) - 1,
                "selected": True,
                "authorized_for_save": False,
                "publish": False,
            }
            history = h + [step]
            path_qs = [q for x in history for q in x["questions"]]
            gate, why, wp = check(source, u, path_qs)
            if (gate, wp) != ("PASS", "PASS"):
                blocked["ORIGINAL_GATE:" + why] += 1
                continue
            raw = parse(u)
            projected = _proof_projection(u, history)
            if raw is None or projected is None:
                blocked["GRANT_OR_WRAPPER"] += 1
                continue
            # Rebuild facts even if presentation wrappers obscure the old subject.
            semantic = current_graph(projected, qs) if projected != u else raw
            if not trusted_graph(projected, semantic):
                blocked["PROJECTION_GRANT"] += 1
                continue
            fresh = _anchors(projected, semantic)
            if any(
                a and (a != b or any(x not in u for x in a))
                for a, b in zip(anchors, fresh, strict=True)
            ):
                blocked["EVIDENCE_LOST_OR_REORDERED"] += 1
                continue
            scores = _scores(u, qs, anchors)
            value = _objective(scores, base, len(history))
            step.update(
                diff=list(
                    unified_diff(
                        t.splitlines(True),
                        u.splitlines(True),
                        fromfile="before",
                        tofile="after",
                    )
                ),
                scores=scores,
                objective=value,
                original_gate=[gate, why, wp],
                checkpoint=_checkpoint(u, history, step["budget"], raw),
                semantic_checkpoint=_checkpoint(
                    projected, history, step["budget"], semantic
                ),
            )
            traces.append(step | {"selected": False})
            children.append((u, history, seen | {_key(u)}, value, raw))
            if strategy == "fixed_answer":
                break
        return sorted(children, key=rank, reverse=True)

    states = [initial]
    for _ in range(max_steps):
        children = [child for state in states for child in expand(state)]
        if not children:
            break
        children.sort(key=rank, reverse=True)
        if strategy == "rolling":
            # Two-ply receding horizon. Only commit the first real transition.
            ranked = [
                (max([rank(child), *(rank(grand) for grand in expand(child))]), child)
                for child in children
            ]
            future, chosen = max(ranked, key=lambda pair: pair[0])
            if future <= rank(states[0]):
                break
            states = [chosen]
        elif strategy in {"greedy", "fixed_answer", "single"}:
            if rank(children[0]) <= rank(states[0]):
                break
            states = children[:1]
        elif strategy == "beam":
            states = children[:beam_width]
        else:
            states = children
        best = max([best, *states], key=rank)
        if capped:
            break
    if best[1] and callable(analysis) and parse(best[0]) is None:
        blocked["FINAL_GRANT_REVOKED"] += 1
        best = initial
    final, history, _, value, _ = best
    return {
        "version": "BT004-plan.3",
        "strategy": strategy,
        "original": source,
        "final": final,
        "changed": bool(history),
        "rounds": history,
        "round_count": len(history),
        "budget": budget,
        "remaining_budget": budget - len(history),
        "objective": value,
        "baseline": base,
        "explored_states": attempts,
        "checkpoints": traces,
        "truncated": capped,
        "exact_complete": strategy == "exact" and not capped,
        "blocked": dict(blocked),
        "publish": False,
        "authorized_for_save": False,
    }


def reparse_plan(source, questions, parser, **options):
    if not callable(parser):
        raise TypeError("parser must be callable")
    return plan(source, questions, parser, **options)
