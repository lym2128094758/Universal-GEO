"""Versioned comparison pool. Isolate free rewrites and deduplicate by full text."""

import re
from statistics import mean

from geo.build_strategy import fingerprint
from geo.studio.engine_v3_lab import measure, proposals
from geo.studio.engine_v4_oava import render_oava
from geo.studio.engine_v4_plan import expanded
from geo.studio.fix001_eligibility import VERSION, Scope
from geo.studio.fix001_proof import inspect
from geo.studio.fix001_qa import bound_slots, relation

EXTRA = {
    "bind_block": (6, "参数与工况原句独立分段"),
    "definition": (5, "原文定义"),
    "qualified": (14, "适用范围和条件"),
    "title": (11, "标题与原文范围"),
    "time": (7, "时间说明"),
    "term": (15, "术语原文"),
}


def substantive(t, r):
    """Separate pure typography or fixed captions from a change in substance/order."""
    if r["operation"] in (
        "noop",
        "seam",
        "bind_block",
        "section",
        "definition",
        "parameter",
        "evidence",
        "time",
        "term",
        "qualified",
        "entity",
        "service",
    ):
        return False
    compact = lambda x: re.sub(r"\s", "", x)
    return compact(t) != compact(r["text"])


def profile_pool(t, qs, *, frozen=(), extra=None, external=None, scope=None):
    scope = (
        scope
        if scope is not None
        else Scope(fingerprint(t), True, True, True, bool(frozen))
    )
    if not scope.active or not scope.research or scope.source != fingerprint(t):
        raise PermissionError("inactive or stale source")
    base = expanded(
        t, qs, frozen=frozen or ([(0, len(t))] if scope.frozen else []), extra=extra
    )
    qs = base["questions"]
    anchors = [z["evidence"] for z in base["diagnosis"]]
    rows = base["candidates"]
    seen = {r["text"] for r in rows}

    def add(key, op, name, parent, rs, targets, v):
        if v in seen:
            return
        seen.add(v)
        m = measure(v, qs, anchors)
        rows.append(
            {
                "id": key,
                "operation": op,
                "strategy": parent,
                "name": name,
                "ranges": rs,
                "targets": targets,
                "text": v,
                "prompt": "",
                "search": m,
                "scores": [
                    x["value"] - y["baseline"]
                    for x, y in zip(m, base["diagnosis"], strict=True)
                ],
            }
        )

    if not base["blocked"] and extra is None:
        for op, rs, _ in proposals(t, qs, list(range(1, 16))):
            if op in EXTRA:
                i, label = EXTRA[op]
                add(op, op, label, i, rs, [], render_oava(t, op, rs))
        from geo.studio.fix001_source import source_slots

        for a, b, q in list(source_slots(t, qs))[:3]:
            add(
                "source-" + str(a),
                "E06",
                "原文导读问答（派生问题）",
                3,
                [(a, b)],
                [q],
                render_oava(t, "E06", [(a, b)], q),
            )
        bound = bound_slots(t, qs)
        for a, b, q in bound:
            rs = [(a, b)]
            add(
                "bound-" + str(qs.index(q)),
                "E06",
                "原句绑定短答",
                3,
                rs,
                [q],
                render_oava(t, "E06", rs, q),
            )
        if len(bound) > 1:
            two = sorted(bound[:2])
            if two[0][1] <= two[1][0]:
                v = t
                for a, b, q in reversed(two):
                    v = render_oava(v, "E06", [(a, b)], q)
                add(
                    "bound-joint",
                    "joint",
                    "双问题逐项绑定",
                    3,
                    [(a, b) for a, b, q in two],
                    [q for a, b, q in two],
                    v,
                )
        for name, item in (external or {}).items():
            if (
                name not in ("A1", "A2")
                or not isinstance(item.get("text"), str)
                or not item["text"].strip()
                or len(item["text"]) > 60000
            ):
                continue
            add(
                "model-" + name,
                "rewrite",
                "普通 GEO" if name == "A2" else "本机原句试改",
                None,
                [],
                [],
                item["text"],
            )
    unique = {}
    for r in rows:
        op = r["operation"]
        z = inspect(
            t,
            qs,
            op,
            r["ranges"],
            r["targets"],
            r["text"],
            scope,
            anchors=anchors,
            seam=r.get("proof", {}).get("position"),
            relation=relation,
        )
        if r["id"].startswith("source-"):
            from geo.studio.fix001_source import source_binding, source_slots

            a, b = r["ranges"][0]
            q = r["targets"][0]
            if (a, b, q) not in set(source_slots(t, qs)):
                raise ValueError("source drift")
            z = inspect(
                t,
                [*qs, q],
                op,
                [(a, b)],
                [q],
                r["text"],
                scope,
                anchors=[*anchors, t[a:b]],
                relation=source_binding,
            )
            r["derived_question"] = q
        r.update(z)
        r["substantive"] = substantive(t, r)
        r["variant_id"] = unique.setdefault(r["text"], len(unique))
        r["expected"] = mean(r["scores"])
        r["observed"] = None
        r["review"] = "未人工评价"
        r["instruction"] = (
            "按原文定位并核对完整条件与归属。" if op != "noop" else "不改稿"
        )
    assert len({r["id"] for r in rows}) == len(rows)
    base["selector_version"] = VERSION
    ok = [r for r in rows if r["eligible"] and min(r["scores"]) >= 0]
    best = max(ok, key=lambda r: (r["expected"], -r["cost"]), default=rows[0])
    base["selected_id"] = best["id"]
    base["reason"] = explain(base, best)
    return base


def explain(base, best):
    if best["id"] != "noop":
        return f"{best['name']}。可见问题代理均值变化 {best['expected']:+.4f}。仅供复核，无发布授权。"
    if base["blocked"]:
        return "冻结、授权限制或事实冲突。保留原稿。"
    if any(not x["evidence"] for x in base["diagnosis"]):
        return "缺少问题对应证据。保留原稿。"
    rows = base["candidates"][1:]
    if not rows:
        return "没有适用的编辑槽。"
    if any(x["eligible"] for x in rows):
        return "合格改稿未改善可见问题的稳健收益。"
    if any(x["qualification"]["level"] == 2 for x in rows):
        return "语义或问题前提未证实，需要复核。"
    return "改稿未通过确定性核验或缺少授权证据。"
