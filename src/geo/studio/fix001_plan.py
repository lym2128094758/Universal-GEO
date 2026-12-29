"""Bounded research path replay. A checkpoint never grants write access."""

from dataclasses import replace
from statistics import mean

from geo.build_strategy import fingerprint
from geo.studio.core002_patch import check, replay
from geo.studio.engine_v3_lab import locations, measure, slices
from geo.studio.engine_v4_plan import expanded, plans
from geo.studio.fix001_eligibility import Scope
from geo.studio.fix001_proof import inspect

VERSION = "FIX001-path-v1"


def scope_at(original, body, resolve):
    # Authorize against the persisted version, then bind a read-only derived step.
    scope = resolve()
    if (
        type(scope) is not Scope
        or scope.source != fingerprint(original)
        or scope.active is not True
        or scope.research is not True
        or scope.frozen
    ):
        raise PermissionError("stale, frozen or withdrawn")
    return replace(scope, source=fingerprint(body))


def delta(t, v):
    if not t or not v or t == v:
        raise ValueError("empty edit")
    start = end = 0
    while start < min(len(t), len(v)) and t[start] == v[start]:
        start += 1
    while end < min(len(t), len(v)) - start and t[-1 - end] == v[-1 - end]:
        end += 1
    a = len(t[:start].encode())
    b = len(t[: len(t) - end].encode())
    patch = {
        "before": t[start : len(t) - end],
        "after": v[start : len(v) - end],
        "bytes": [a, b],
        "allowed": [a, b],
        "version": fingerprint(t),
        "before_sha256": fingerprint(t),
        "after_sha256": fingerprint(v),
    }
    if replay(t, patch) != v or replay(v, patch, undo=True) != t:
        raise ValueError("round trip")
    return patch


def snapshot(body, qs, anchors, baseline):
    search = measure(body, qs, anchors)
    changes = [x["value"] - b for x, b in zip(search, baseline, strict=True)]
    return {
        "text": body,
        "hash": fingerprint(body),
        "blocks": slices(body),
        "locations": locations(body, qs),
        "evidence": [
            [body.index(a), body.index(a) + len(a)] if a and a in body else None
            for a in anchors
        ],
        "search": search,
        "gains": changes,
        "score": mean(changes),
        "worst": min(changes),
    }


def attempt(
    original, current, qs, anchors, baseline, edit, resolve, relation, remaining
):
    t = current["text"]
    if fingerprint(t) != current["hash"]:
        raise ValueError("stale checkpoint")
    scope = scope_at(original, t, resolve)
    v = edit["text"]
    p = delta(t, v)
    amount = max(len(p["before"]), len(p["after"]))
    if amount > remaining:
        raise ValueError("budget")
    verdict = inspect(
        t,
        qs,
        edit["operation"],
        edit["ranges"],
        edit["targets"],
        v,
        scope,
        anchors=anchors,
        seam=edit.get("position"),
        relation=relation,
    )
    gate, reason, wp = check(original, v, qs)
    after = snapshot(v, qs, anchors, baseline)
    eligible = bool(
        verdict["eligible"] and gate == wp == "PASS" and all(after["evidence"])
    )
    return {
        "patch": p,
        "operation": edit["operation"],
        "ranges": edit["ranges"],
        "targets": edit["targets"],
        "delta_cost": amount,
        "remaining": remaining - amount,
        "inspect": verdict,
        "whole": gate,
        "whole_reason": reason,
        "whole_wp": wp,
        "can_extend": eligible,
        "after": after,
        "production": False,
    }


def recover(root, steps):
    text = root
    for event in steps:
        text = replay(text, event["patch"])
        if (
            text != event["after"]["text"]
            or fingerprint(text) != event["after"]["hash"]
        ):
            raise ValueError("checkpoint mismatch")
    for event in reversed(steps):
        text = replay(text, event["patch"], undo=True)
    if text != root:
        raise ValueError("failed restoration")
    return text


def actions(data, original):
    """Generate each unused question separately. Never use a previous generated answer as evidence."""
    from geo.studio.engine_v4_oava import render_oava
    from geo.studio.fix001_qa import bound_slots
    from geo.studio.rd4_interventions import arms

    generated = set()

    t = data["original"]
    qs = data["questions"]
    choices = data["candidates"]
    for q in qs:
        if q in t:
            continue
        job, variants = arms(t, [q] + [other for other in qs if other != q])
        v = variants["E06"]["text"]
        if v == t or not job["choices"]:
            continue
        a, b = job["choices"][0]["span"]
        if original.count(t[a:b]) != 1:
            continue
        generated.add(v)
        yield {
            "operation": "E06",
            "ranges": [(a, b)],
            "targets": [q],
            "text": v,
            "proof": {},
        }
    for a, b, q in bound_slots(t, qs):
        if q in t or original.count(t[a:b]) != 1:
            continue
        v = render_oava(t, "E06", [(a, b)], q)
        if v not in generated:
            generated.add(v)
            yield {
                "operation": "E06",
                "ranges": [(a, b)],
                "targets": [q],
                "text": v,
                "proof": {},
                "bound": True,
            }
    for x in choices:
        if x["operation"] not in ("E06", "noop", "joint") and all(
            original.count(t[a:b]) == 1 for a, b in x["ranges"]
        ):
            yield x


def compare(original, qs, resolve, *, relation=None, depth=3, budget=512, width=4):
    if (
        type(depth) is not int
        or not 1 <= depth <= 3
        or type(budget) is not int
        or not 1 <= budget <= 512
        or type(width) is not int
        or not 1 <= width <= 4
    ):
        raise ValueError("unsupported search bound")
    scope_at(original, original, resolve)
    initial = expanded(original, qs)
    qs = initial["questions"]
    anchors = [r["evidence"] for r in initial["diagnosis"]]
    baseline = [r["baseline"] for r in initial["diagnosis"]]
    root = snapshot(original, qs, anchors, baseline)
    nodes = []
    events = []
    seen = {}

    def visit(state, remaining, path, chain):
        t = state["text"]
        scope = scope_at(original, t, resolve)
        key = (state["hash"], remaining, tuple(sorted(path)))
        if key in seen:
            return seen[key]
        idx = len(nodes)
        seen[key] = idx
        node = {
            "hash": state["hash"],
            "depth": len(path),
            "cost": budget - remaining,
            "score": state["score"],
            "worst": state["worst"],
            "steps": path,
            "chain": chain,
            "next": {},
        }
        nodes.append(node)
        if (
            len(path) >= depth
            or not remaining
            or not all(anchors)
            or scope.recommend is not True
            or scope.review is not True
        ):
            return idx
        data = initial if not path else expanded(t, qs)
        if data["blocked"]:
            return idx
        for x in actions(data, original):
            if len(node["next"]) >= width:
                break
            op = x["operation"]
            if op in ("noop", "joint") or x["text"] == t:
                continue
            n = x["proof"].get("position")
            identity = (
                op
                + ":"
                + (
                    str(len(t[:n].replace("\n", "")))
                    if op == "seam"
                    else fingerprint(
                        str(x["targets"]) + str([t[a:b] for a, b in x["ranges"]])
                    )
                )
            )
            if identity in path:
                continue
            edit = {k: x[k] for k in ("operation", "text", "ranges", "targets")} | {
                "position": n
            }
            try:
                event = attempt(
                    original,
                    state,
                    qs,
                    anchors,
                    baseline,
                    edit,
                    resolve,
                    relation,
                    remaining,
                )
            except ValueError as exc:
                if str(exc) != "budget":
                    raise
                continue
            event.update(parent=idx, key=identity, bound=bool(x.get("bound")))
            eid = len(events)
            events.append(event)
            if not event["can_extend"]:
                continue
            node["next"][identity] = visit(
                event["after"], event["remaining"], [*path, identity], [*chain, eid]
            )
        return idx

    visit(root, budget, [], [])
    methods = plans(nodes)
    # The original comparator uses the primary question only.
    methods["fixed"] = next(
        (
            j
            for j in nodes[0]["next"].values()
            if not events[nodes[j]["chain"][0]]["bound"]
            and events[nodes[j]["chain"][0]]["operation"] == "E06"
            and events[nodes[j]["chain"][0]]["targets"] == qs[:1]
        ),
        0,
    )
    methods["noop"] = 0
    methods["single"] = max(
        [0, *nodes[0]["next"].values()],
        key=lambda i: (
            nodes[i]["worst"] >= 0,
            nodes[i]["score"],
            -nodes[i]["cost"],
            -i,
        ),
    )
    for i in set(methods.values()):
        path = [events[j] for j in nodes[i]["chain"]]
        if any(not e["can_extend"] for e in path):
            raise ValueError("ineligible ancestor")
        recover(original, path)
    final_scope = scope_at(original, original, resolve)
    if final_scope.review is not True or final_scope.recommend is not True:
        methods = dict.fromkeys(methods, 0)
    return {
        "version": VERSION,
        "root": root,
        "anchors": anchors,
        "questions": qs,
        "nodes": nodes,
        "events": events,
        "methods": methods,
        "production": False,
    }
