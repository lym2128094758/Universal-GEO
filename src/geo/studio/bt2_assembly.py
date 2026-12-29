"""Independently reproduce approved component programs and retain undo evidence."""

from geo.build_strategy import fingerprint
from geo.studio.bt2_binding import relation
from geo.studio.bt2_components import BLOCKED_POLICY, CONTEXT, diagnostics, project
from geo.studio.bt2_source import derive
from geo.studio.core002_patch import check, patch, replay
from geo.studio.engine_v4 import render_checked
from geo.studio.engine_v4_scope import issue
from geo.studio.fix001_eligibility import evaluate
from geo.studio.mvp_api import conflicts
from geo.studio.rd3_order import sequence_review

VERSION = "bt2-assembly.1"


def _fixes(old, new):
    left = 0
    while left < min(len(old), len(new)) and old[left] == new[left]:
        left += 1
    right = 0
    while right < min(len(old), len(new)) - left and old[-1 - right] == new[-1 - right]:
        right += 1
    return left, len(old) - right, new[left : len(new) - right]


def _provenance(source, text, edit):
    if project(source, edit) != text:
        raise ValueError("component replay")
    edit["mode"]
    rs = [tuple(r) for r in edit["ranges"]]
    out = []
    for a, b in rs:
        anchor = source[a:b]
        starts = []
        offset = 0
        while (n := text.find(anchor, offset)) >= 0:
            starts.append(n)
            offset = n + max(1, len(anchor))
        if not starts:
            raise ValueError("component evidence deleted")
        out.append((starts[0], starts[0] + len(anchor)))
    return out


def _proof(source, questions, edit, candidate):
    m = edit["mode"]
    rs = [tuple(r) for r in edit["ranges"]]
    targets = edit["questions"]
    g, w, p = check(
        source, candidate, [*questions, *[q for q in targets if q not in questions]]
    )
    issues = []
    if conflicts(source) or BLOCKED_POLICY.search(source):
        issues.append("SOURCE_CONFLICT_OR_REVISION")
    if any(CONTEXT.search(source[a:b]) for a, b in rs):
        issues.append("CONTEXT_DEPENDENCY")
    if sequence_review(source, candidate):
        issues.append("ORDER_SIGNAL")
    if m in ("qa", "joint", "derived"):
        op = "joint" if m == "joint" else "E06"
        _, proof = render_checked(
            source,
            [*questions, *[q for q in targets if q not in questions]],
            op,
            rs,
            targets,
        )
        risks = [
            (derive if m == "derived" else relation)(source, a, b, q)["status"]
            for (a, b), q in zip(rs, targets, strict=True)
        ]
        issues.extend(s for s in risks if s != "SUPPORTED")
        old = issue(source, {"operation": op, "ranges": rs, "targets": targets})
        if old and m != "derived":
            issues.append(old)
        issues.extend(proof["reasons"])
        state = proof["state"]
    elif m == "lead":
        _, proof = render_checked(source, questions, "lead", rs, [])
        state = proof["state"]
        issues.extend(proof["reasons"])
    else:
        state = "REVIEW_REQUIRED"
        issues.append("DISPLAY_OR_DUPLICATION_UNPROVEN")
    if g == "BLOCK" or p == "BLOCKED":
        state = "HARD_BLOCK"
    elif state == "AUTO_PASS" and issues:
        state = "REVIEW_REQUIRED"
    return state, g, w, p, tuple(dict.fromkeys(issues))


def assemble(
    source, questions, components, scope, grants, *, expected=None, as_of=None
):
    """Choose only IDs from a rebuilt catalog. Each actual change retains its inverse."""
    if not 1 <= len(components) <= 3 or len(components) != len(set(components)):
        raise ValueError("component count")
    if scope.source != fingerprint(source) or not scope.active or not scope.research:
        raise PermissionError("stale grant")
    root = source
    graph, binding, catalog = diagnostics(
        source, questions, scope.source, grants, as_of=as_of
    )
    ed = {c["id"]: c for c in catalog}
    permitted = [ed[key] for key in components]
    stack = []
    reasons = []
    stages = []
    for original in permitted:
        # For subsequent edits map the same entire source sentence into its new version.
        ranges = []
        for a, b in original["ranges"]:
            statement = root[a:b]
            if source.count(statement) != 1:
                raise ValueError("ambiguous relocated range")
            pos = source.index(statement)
            ranges.append((pos, pos + len(statement)))
        for q, (a, b) in zip(original["questions"], ranges, strict=False):
            if q in source or source[a:b].count("。") != 1:
                raise ValueError("duplicate question")
        recipe = original | {"source_version": fingerprint(source), "ranges": ranges}
        candidate = project(source, recipe)
        targets = _provenance(source, candidate, recipe)
        state, gate, why, wp, issues = _proof(source, questions, recipe, candidate)
        stages.append((state, gate, wp))
        reasons.extend(issues)
        a, b, delta = _fixes(source, candidate)
        event = patch(
            source,
            a,
            b,
            delta,
            (
                "QUESTION_ANSWER"
                if recipe["mode"] in ("qa", "derived", "joint")
                else "EXTRACTIVE_SUMMARY"
            ),
            "trusted component replay",
        )
        if (
            replay(source, event) != candidate
            or replay(candidate, event, undo=True) != source
        ):
            raise ValueError("undo proof")
        stack.append(
            {
                "patch": event,
                "ranges": ranges,
                "targets": targets,
                "id": recipe["id"],
                "gate": gate,
                "wp13": wp,
                "state": state,
                "reason": why,
            }
        )
        source = candidate
        if state == "HARD_BLOCK" or scope.frozen:
            break
    if expected is not None and source != expected:
        raise ValueError("different candidate")
    changed = source != root
    combined_questions = list(
        dict.fromkeys([*questions, *[q for z in permitted for q in z["questions"]]])
    )
    gate, why, wp = check(root, source, combined_questions)
    state = (
        "HARD_BLOCK"
        if any(s == "HARD_BLOCK" for s, g, w in stages)
        else "AUTO_PASS"
        if all(s == "AUTO_PASS" and g == "PASS" and w == "PASS" for s, g, w in stages)
        else "REVIEW_REQUIRED"
    )
    if gate == "BLOCK" or wp == "BLOCKED":
        state = "HARD_BLOCK"
    if len(stack) != len(components):
        reasons.append("INCOMPLETE_STACK")
    if not changed:
        reasons.append("UNCHANGED")
    anchors = all(q["spans"] for q in binding)
    cost = sum(
        max(0, len(z["patch"]["after"]) - len(z["patch"]["before"])) for z in stack
    ) / len(root)
    verdict = evaluate(
        root,
        source,
        scope,
        evidence=True,
        replayed=True,
        gate=gate,
        wp=wp == "PASS",
        proof=state,
        anchors=anchors,
        cost=cost,
        issues=reasons,
    )
    restored = source
    for z in reversed(stack):
        restored = replay(restored, z["patch"], undo=True)
    assert restored == root
    return {
        "text": source,
        "qualification": verdict,
        "proof": {
            "state": state,
            "operation_version": VERSION,
            "reasons": list(dict.fromkeys(reasons)),
            "stack": stack,
            "original_version": fingerprint(root),
            "candidate_version": fingerprint(source),
        },
        "cost": cost,
        "gate": gate,
        "gate_reason": why,
        "risk": state if gate == "PASS" else gate,
        "wp13": wp == "PASS",
        "restored": True,
        "graph_version": graph["version"],
        "authorized_for_save": False,
    }
