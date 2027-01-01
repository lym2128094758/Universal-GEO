"""Per-alert evidence and counterfactual edits. Local protected originals only."""

import argparse
from collections import Counter

from geo.studio import bt5_safety as safety
from scripts import geo012_graph as dep
from scripts import geo012_ops as ops
from scripts.geo012_run import BASE, OUT, PANEL, emit, old, prior, read, require, scope


def stress(write=False):
    docs, groups = old.visible(PANEL, BASE)
    samples = {r["id"]: r["text"] for r in docs}
    by = {k: dep.graph(s) for k, s in samples.items()}
    units = []
    mutations = []
    for r in read(OUT / "audit.csv"):
        k, v, op = (r[x] for x in ("family", "version", "op"))
        s = samples[k]
        f, t = prior.propose(s, prior.bind(s), op, v)
        require(prior.prove(s, f, t, op, v) and not old.old.guard(groups[k][0]), "base")
        base = Counter(scope(s, s))
        current = Counter(scope(s, t))
        g = by[k]
        for i, n in enumerate(g):
            if not current[n.text]:
                continue
            current[n.text] -= 1
            prior_alert = int(base[n.text] > 0)
            base[n.text] -= prior_alert
            position = "UNKNOWN"
            if r["closure_start"] != "UNKNOWN":
                position = (
                    "INSIDE"
                    if int(r["closure_start"]) <= n.a < int(r["closure_end"])
                    else "OUTSIDE"
                )
            suspect = bool(
                dep.FALSE.search(n.text)
                and not safety._warning(dep.FALSE.sub("", n.text))
                and not safety._HEAD.match(n.text)
            )
            units.append(
                {
                    "family": k,
                    "version": v,
                    "op": op,
                    "body": r["body"],
                    "node": i,
                    "start": n.a,
                    "end": n.b,
                    "origin": "SOURCE" if prior_alert else "NEW_ALERT",
                    "region": position,
                    "status": n.status,
                    "has_edge": int(bool(n.edges)),
                    "head": int(bool(safety._HEAD.match(n.text))),
                    "warning": int(bool(safety._warning(n.text))),
                    "lexical_suspect": int(suspect),
                    "semantic_gold": "UNKNOWN",
                }
            )
        require(not +current, "unmapped alert")
    seen = set()
    for r in read(OUT / "offers.csv"):
        k, v, op = (r[x] for x in ("family", "version", "op"))
        if v in prior.VERSIONS or r["shadow"] != "PASS" or r["body"] in seen:
            continue
        s, g = samples[k], by[k]
        require(not old.old.guard(groups[k][0]), "scope")
        p, t, _ = ops.propose(
            s,
            g,
            op,
            v != "L",
            {"R": "inline", "F": "focus", "G": "compact"}.get(v, "block"),
        )
        require(
            p
            and ops.verify(s, t, p) == "PASS"
            and g[p.lo].a == int(r["start"])
            and g[p.hi].b == int(r["end"]),
            "regenerate",
        )
        seen.add(r["body"])
        n = g[p.seed]
        changes = {
            "OWNER": t.replace(
                n.owner if n.owner in t else n.owner[0], "某替代主体", 1
            ),
            "OUTSIDE": t + "新增无据内容。",
        }
        for label, tag in zip(
            ("TIME", "NEGATION", "CONDITION", "RANGE", "VALUE"), n.tags, strict=True
        ):
            if tag and tag[0] in t:
                changes[label] = t.replace(tag[0], "变更值", 1)
        if p.hi > p.lo and g[p.lo + 1].text in t:
            changes["DROP_FOLLOWING"] = t.replace(g[p.lo + 1].text, "", 1)
        for action, changed in changes.items():
            require(t != changed, "invalid mutation")
            observed = ops.verify(s, changed, p)
            mutations.append(
                {
                    "family": k,
                    "version": v,
                    "op": op,
                    "body": r["body"],
                    "current_gate": r["gate"],
                    "action": action,
                    "observed": observed,
                    "detected": int(observed != "PASS"),
                    "data": "PANEL_MUTATION",
                }
            )
    emit("alerts.csv", units, write)
    emit("mutations.csv", mutations, write)
    print(
        "alerts",
        len(units),
        Counter(r["origin"] for r in units),
        Counter(r["region"] for r in units),
    )
    print(
        "mutations",
        len(seen),
        len(mutations),
        Counter(r["action"] for r in mutations),
        Counter(r["detected"] for r in mutations),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    stress(p.parse_args().export)
