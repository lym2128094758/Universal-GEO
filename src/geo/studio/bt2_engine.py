"""Build typed candidates and select a verified document for supervised review."""

import re
from statistics import mean

from geo.build_strategy import fingerprint
from geo.studio.bt2_assembly import assemble
from geo.studio.bt2_binding import relation
from geo.studio.bt2_candidate import attach, candidates, deduplicate
from geo.studio.bt2_components import diagnostics
from geo.studio.bt2_source import derive
from geo.studio.engine_v3_guard import spans
from geo.studio.engine_v3_lab import measure
from geo.studio.fix001_eligibility import Scope
from geo.studio.fix001_pool import profile_pool

VERSION = "V4-BT002.2"


def _refresh_inherited_qa(source, row):
    if (
        row["operation"] not in {"E06", "conditional_qa", "joint"}
        or not row["eligible"]
    ):
        return
    pairs = list(zip(row["ranges"], row["targets"], strict=True))
    checker = derive if row.get("derived_question") else relation
    statuses = [checker(source, a, b, q)["status"] for (a, b), q in pairs]
    if pairs and all(status == "SUPPORTED" for status in statuses):
        return
    flags = ["CURRENT_QA_PREMISE_UNPROVEN", *[s for s in statuses if s != "SUPPORTED"]]
    row["eligible"] = False
    row["risk"] = "REVIEW_REQUIRED"
    proof = row["proof"]
    row["proof"] = proof | {
        "state": "REVIEW_REQUIRED",
        "proof_status": "REVIEW_REQUIRED",
        "reasons": list(dict.fromkeys(proof["reasons"] + flags)),
    }
    qualification = row["qualification"]
    row["qualification"] = qualification | {
        "level": 2,
        "state": "REVIEW_ELIGIBLE",
        "recommend": False,
        "draft": False,
        "experiment": "isolated_negative",
        "actions": qualification["actions"][:3],
        "roles": qualification["roles"][:3],
        "failures": qualification["failures"]
        | {"L3": list(dict.fromkeys(qualification["failures"]["L3"] + flags))},
    }


def pool(
    source,
    questions,
    *,
    article_id="preview",
    frozen=(),
    external=None,
    extra=None,
    components=(),
    as_of=None,
    audit=None,
):
    base = profile_pool(
        source, questions, frozen=frozen, external=external, extra=extra
    )
    qs = base["questions"]
    rows = base["candidates"]
    scope = Scope(
        fingerprint(source), True, True, True, bool(frozen or base["blocked"])
    )
    spans_allowed = () if scope.frozen else spans(source)
    graph, binding, catalog = diagnostics(
        source, qs, article_id, spans_allowed, as_of=as_of
    )
    spec = {c["id"]: c for c in catalog}
    for i, r in enumerate(rows):
        _refresh_inherited_qa(source, r)
        r["short_answer"] = r["operation"] == "E06"
        rows[i] = attach(article_id, source, r)
    anchors = [x["evidence"] for x in base["diagnosis"]]
    if components and (scope.frozen or not all(z in spec for z in components)):
        raise PermissionError("unavailable components")
    batches = [(k,) for k in spec] if not components else [tuple(components)]
    if not components and all(anchors):
        clean = [c for c in catalog if c["mode"] in ("qa", "derived")]
        unique = {}
        for c in clean:
            unique.setdefault(tuple(c["ranges"][0]), c["id"])
        if len(unique) >= 2:
            batches.append(tuple(list(unique.values())[:2]))
    for batch in batches:
        try:
            record = assemble(source, qs, batch, scope, spans_allowed, as_of=as_of)
        except (PermissionError, ValueError, KeyError) as exc:
            if audit is not None:
                audit.append(
                    {
                        "ids": list(batch),
                        "state": "ERROR",
                        "reason": f"{type(exc).__name__}: {exc}",
                    }
                )
            if components:
                raise
            continue
        identifier = batch[0] if len(batch) == 1 else "combo-" + "-".join(batch)
        selected = spec[batch[0]]
        kinds = {spec[k]["mode"] for k in batch}
        op = (
            "E06"
            if kinds <= {"derived", "qa"} and len(batch) == 1
            else "joint"
            if kinds == {"joint"}
            else "bt2-" + selected["component"]
        )
        if audit is not None and len(batch) > 1:
            op = "bt2-COMPOSE"
        edit_type = (
            "extractive_qa"
            if op in ("E06", "joint")
            else "reorder"
            if kinds == {"lead"}
            else "component"
        )
        substantive = edit_type != "component" or bool(
            kinds & {"summary", "index", "table", "lead"}
        )
        # Captions and whitespace are exposure variants only.
        v = record["text"]
        if not components and any(
            r["text"] == v and r["eligible"] and record["qualification"]["recommend"]
            for r in rows
        ):
            if audit is not None:
                audit.append(
                    {
                        "ids": list(batch),
                        "state": "ALIAS",
                        "reason": "QUALIFIED_IDENTICAL_BODY",
                    }
                )
            continue
        metrics = measure(v, qs, anchors)
        scores = [
            m["value"] - diag["baseline"]
            for m, diag in zip(metrics, base["diagnosis"], strict=True)
        ]
        rs = (
            selected["ranges"]
            if len(batch) == 1
            else sorted({tuple(r) for k in batch for r in spec[k]["ranges"]})
        )
        ev = tuple(dict.fromkeys(f for k in batch for f in spec[k]["evidence"]))
        row = record | {
            "id": identifier,
            "operation": op,
            "strategy": selected["parent"],
            "name": selected["label"],
            "ranges": rs,
            "targets": selected["questions"],
            "prompt": "",
            "search": metrics,
            "scores": scores,
            "substantive": substantive,
            "eligible": record["qualification"]["recommend"],
            "derived_question": selected["questions"][0]
            if kinds == {"derived"}
            else None,
            "instruction": selected["instruction"],
            "component_ids": list(batch),
            "short_answer": op == "E06",
            "method": "COMPONENT_ASSEMBLY",
        }
        semantic = None
        target_offsets = []
        if len(batch) == 1:
            target_offsets = record["proof"]["stack"][0]["targets"]
            if op in ("E06", "joint") and record["qualification"]["recommend"]:
                semantic = fingerprint(
                    repr(
                        (
                            edit_type,
                            tuple(map(tuple, rs)),
                            tuple(selected["questions"]),
                            tuple(target_offsets),
                            tuple(ev),
                        )
                    )
                )
        row = attach(
            article_id,
            source,
            row,
            generator=VERSION,
            template=selected["template"],
            evidence=ev,
            facts=ev,
            targets=target_offsets,
            semantic=semantic,
            edit_type=edit_type,
        )
        rows.append(row)
    ranked = list(candidates(source, rows))
    rankable = deduplicate(ranked)
    ids = {r["id"] for r in rankable}
    for r in rows:
        r["rankable"] = r["id"] in ids
    base.update(
        selector_version=VERSION,
        facts=graph,
        query_bindings=binding,
        components=catalog,
        rankable=[r["id"] for r in rankable],
        dedup={
            "raw": len(rows),
            "byte": len({r["text"] for r in rows}),
            "normalized": len({re.sub(r"\s+", "", r["text"]) for r in rows}),
            "qualified": len(ranked),
            "rankable": len(rankable),
        },
    )
    return base


def choose(preview):
    """Keep formatting separate from substantive selection."""
    rows = [
        r
        for r in preview["candidates"]
        if r["rankable"] and r["candidate"]["delivery_status"] == "UNAPPROVED"
    ]
    if not rows:
        return preview["candidates"][0]
    safe = [r for r in rows if min(r["scores"]) >= -0.00000001]
    substantive = [
        r for r in safe if r["substantive"] and mean(r["scores"]) > 0.00000001
    ]
    original = rows[0]
    # Formatting alone cannot win on a tiny positive lexical score.
    return max(
        substantive,
        key=lambda r: (mean(r["scores"]), min(r["scores"]), -r["cost"]),
        default=original,
    )


def preview(source, questions, **kwargs):
    z = pool(source, questions, **kwargs)
    winner = choose(z)
    z["selected_id"] = winner["id"]
    z["reason"] = (
        "证据与完整稿通过复验，且可见问题代理改善。须人工审核。"
        if winner["id"] != "noop"
        else "目前无同时通过完整核验并改善可见问题的实质稿。保留原稿。"
    )
    return z
