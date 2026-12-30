"""Two-step controlled study, fresh authorization and whole-document checks at every edge."""

import re
from collections import Counter
from dataclasses import dataclass, replace
from itertools import combinations

from geo.application import unified_competition as first
from geo.decision.solver_cpsat import Budget, Constraints, Option, optimize
from geo.experiments.geo006_guard import guarded
from geo.experiments.geo006_scoring import score_pair
from geo.strategies.predicates import Signal
from geo.studio.bt5_workbench import _check
from geo.studio.review001 import alternatives

LEAD = "conclusion_lead"
SUMMARY = "structured_summary"
SPLIT = "FOCUS"
HEAD = (LEAD, SUMMARY)


@dataclass(frozen=True)
class Action:
    name: str
    method: str
    lo: int
    hi: int
    version: str


@dataclass(frozen=True)
class Trial:
    path: tuple[str, ...]
    status: str
    score: int | None
    cost: int
    paragraphs: int
    applied: tuple[first.Candidate, ...]
    whole_checks: int


def _offers(c):
    for row in first.generate_edits(c.source, c.questions, budget=1000):
        if row["mechanism"] in HEAD and row["state"] != "HARD_BLOCK":
            a, b = row["spans"][0][0], row["spans"][-1][1]
            yield row["mechanism"], c.source[a:b], row["text"]
    split = alternatives(c.source, c.questions).get(SPLIT)
    if split:
        yield SPLIT, split["quote"], split["text"]


def actions(c):
    if first.guard(c):
        return ()
    result = []
    for method, run, _ in _offers(c):
        if c.source.count(run) == 1:
            start = c.source.index(run)
            result.append(
                Action(
                    f"A{len(result) + 1}",
                    method,
                    start,
                    start + len(run),
                    first.digest(c.source),
                )
            )
    return tuple(result)


def conflict(a, b):
    if max(a.lo, b.lo) < min(a.hi, b.hi):
        return "OVERLAPPING_EVIDENCE"
    if a.method in HEAD and b.method in HEAD:
        # Both operations prepend into the same destination, even for disjoint evidence.
        ids = [f"STR_CORE_{int(first.REFERENCES[x.method][:2]):04}" for x in (a, b)]
        graph = first.registry().graph.combine(
            ids, {"ctx.same_target_block": Signal(True)}
        )
        if graph.issues:
            return graph.issues[0].split(":")[0]
        return "SAME_DESTINATION"
    if a.method == b.method:
        return "REPEATED_OPERATION"
    return None


def recover(original, history):
    text = original
    for receipt in history:
        text = first.replay(text, receipt)
    frozen = text
    for receipt in reversed(history):
        text = first.replay(text, receipt, True)
    if text != original:
        raise ValueError("ROLLBACK")
    return frozen


def whole_gate(c, text):
    proof = _check(c.source, text, list(c.questions))

    # Do not trust local edit validity: independently reconcile every complete statement.
    def inventory(body):
        units = re.findall(r"[^。！？\n]+[。！？]", body)
        if "".join(units) != body.replace("\n", ""):
            raise ValueError("UNSUPPORTED_SENTENCE")
        return Counter(units)

    try:
        preserved = inventory(c.source) == inventory(text)
    except ValueError:
        return False
    return (
        preserved
        and proof["state"] == "REVIEW_REQUIRED"
        and not any(
            proof[k] for k in ("approved", "authorized_for_save", "publish", "training")
        )
    )


def explore(c):
    """Enumerate the feasible-prefix tree over the initial fixed evidence menu.

    A node is materialized once. Counting visited states is separate from construction.
    Only the synthetic no-external-facts context is supported.
    """
    if first.guard(c) or c.definition is not None or c.facts or len(c.questions) != 2:
        raise ValueError("UNSUPPORTED_CONTEXT")
    menu = actions(c)
    tree = {(): Trial((), "ORIGINAL", 0, 0, 0, (), 0)}

    def child(parent, action, offers, context):
        path = parent.path + (action.name,)

        def stop(
            reason,
            cost=parent.cost,
            blocks=parent.paragraphs,
            history=parent.applied,
            checks=parent.whole_checks,
        ):
            return Trial(path, reason, None, cost, blocks, history, checks)

        if action.version != first.digest(c.source):
            return stop("STALE")
        run = c.source[action.lo : action.hi]
        matches = [t for m, s, t in offers if m == action.method and s == run]
        if len(matches) != 1 or context.source.count(run) != 1:
            return stop("RECALL_OR_SCOPE_DRIFT")
        text = matches[0]
        row = first.compile_candidate(context, action.method, text)
        check = guarded(context, row)
        if not check["eligible"]:
            return stop("GATE:" + check["reason"])
        cost = parent.cost + row.cost
        paragraphs = parent.paragraphs + sum(
            max(x.before.count("\n"), x.after.count("\n")) + 1
            for x in row.target_blocks
        )
        if cost > c.chars or paragraphs > c.paragraphs:
            return stop("COMBINED_BUDGET", cost, paragraphs)
        history = (*parent.applied, row)
        if recover(c.source, history) != text:
            raise ValueError("REPLAY")
        if not whole_gate(c, text):
            return stop(
                "WHOLE_VETO", cost, paragraphs, history, parent.whole_checks + 1
            )
        stats = score_pair(c, text, cost)
        return Trial(
            path,
            "REVIEW_ONLY",
            stats["score"],
            cost,
            paragraphs,
            history,
            parent.whole_checks + 1,
        )

    offers = list(_offers(c))
    for a in menu:
        one = child(tree[()], a, offers, c)
        tree[one.path] = one
        if one.status != "REVIEW_ONLY":
            continue
        s = recover(c.source, one.applied)
        current = replace(c, source=s, expected_version=first.digest(s))
        ready = not first.guard(current)
        later = list(_offers(current)) if ready else []
        for b in menu:
            if a == b:
                continue
            key = (a.name, b.name)
            why = conflict(a, b) or (None if ready else "PLAN_STOP")
            tree[key] = (
                Trial(
                    key,
                    why,
                    None,
                    one.cost,
                    one.paragraphs,
                    one.applied,
                    one.whole_checks,
                )
                if why
                else child(one, b, later, current)
            )
    return menu, tree


def order_key(trial):
    return (
        -(trial.score if trial.score is not None else -99),
        len(trial.path),
        trial.cost,
        trial.path,
    )


def compare(c, menu, tree):
    """Search lookups use realized whole-draft scores. CP-SAT sees singles only."""
    rows = []
    root = tree[()]
    singles = [tree[a.name,] for a in menu]

    def emit(label, winner, visited, raw=None):
        detail = raw or {}
        rows.append(
            {
                "method": label,
                "winner": "+".join(winner.path) or "ORIGINAL",
                "score": winner.score,
                "cost": winner.cost,
                "visited": visited,
                "planner_status": detail.get("status", "COMPLETE"),
                "projected": detail.get("projected"),
                "proposed": detail.get("proposal"),
                "verification": detail.get("verification", winner.status),
            }
        )

    best = min([root, *singles], key=order_key)
    emit("SINGLE", best, 1 + len(singles))
    for label, width in (("GREEDY", 1), ("BEAM_2", 2)):
        frontier = [root]
        seen = [root]
        for _ in range(2):
            children = [
                x
                for x in tree.values()
                if x.path and any(x.path[:-1] == p.path for p in frontier)
            ]
            seen.extend(children)
            choices = [
                x for x in children if x.score is not None and x.status == "REVIEW_ONLY"
            ]
            if label == "GREEDY":
                choices = [x for x in choices if x.score > frontier[0].score]
            frontier = sorted(choices, key=order_key)[:width]
            if not frontier:
                break
        emit(label, min(seen, key=order_key), len(seen))
    emit("EXACT_2", min(tree.values(), key=order_key), len(tree))
    if menu:
        # Each action is an option. The solver cannot anticipate order-sensitive rechecks.
        options = tuple(
            Option(a.name, t.score, i, t.cost, t.paragraphs, 0, t.score is not None)
            for i, (a, t) in enumerate(zip(menu, singles, strict=True))
        )
        excludes = tuple(
            (a.name, b.name) for a, b in combinations(menu, 2) if conflict(a, b)
        )
        cp = optimize(
            options, Budget(2, c.chars, c.paragraphs, 0), Constraints(excludes=excludes)
        )
        path = tuple(cp["selected"])
        trial = tree.get(path)
        winner = (
            trial if trial and trial.score is not None and trial.score > 0 else root
        )
        emit(
            "CP_SAT_ADDITIVE",
            winner,
            None,
            {
                "status": cp["status"],
                "projected": sum(tree[k,].score for k in path),
                "proposal": "+".join(path) or "ORIGINAL",
                "verification": trial.status if trial else "UNAVAILABLE",
            },
        )
    return rows
