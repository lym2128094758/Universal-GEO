"""Version-bound Studio previews. Only the existing reviewer can change an article."""

import json
from datetime import UTC, datetime
from difflib import SequenceMatcher

from sqlalchemy import text as sql

from geo.build_lab.mvp_engine import profile, proxy, retrieve
from geo.build_strategy import fingerprint
from geo.studio.engine_delivery import change, reviewer
from geo.studio.engine_v3_api import active
from geo.studio.engine_v3_lab import slices, stops
from geo.studio.engine_v4 import compile_slot
from geo.studio.engine_v4_local import machine
from geo.studio.fix001_api import candidate_view, permit, preview, public_view
from geo.studio.fix001_eligibility import VERSION
from geo.studio.store import Conflict


def simulation(t, v, questions):
    def measure(engine, q, text):
        snapshot = retrieve(
            profile(engine, budget=256, competitor_count=0), q, slices(text)
        )
        return proxy(q, snapshot)

    return [
        {
            "engine": e,
            "question": q,
            "before": measure(e, q, t),
            "after": measure(e, q, v),
        }
        for e in ("GE-01", "GE-02", "GE-05", "GE-06")
        for q in questions
    ]


def diffs(t, v):
    a, b = t.split("\n"), v.split("\n")
    return [
        {
            "kind": k,
            "source_lines": [i + 1, j],
            "candidate_lines": [x + 1, y],
            "before": "\n".join(a[i:j]),
            "after": "\n".join(b[x:y]),
        }
        for k, i, j, x, y in SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
        if k != "equal"
    ]


def fetch(st, s, key, plan, p, namespace):
    if type(p["run"]) is not int or p["run"] < 1:
        raise ValueError("请选择版本")
    row = next(
        (
            r
            for r in st.read(s, namespace + "_trial", key, history=True)
            if r["revision"] == p["run"]
        ),
        None,
    )
    if (
        not row
        or row["body"]["original"] != plan["retained"]
        or row["body"]["questions"] != plan["queries"]
    ):
        raise PermissionError()
    return row["body"]


def handoff(plan, row):
    if (
        not plan["external"]
        or stops(plan)
        or not row.get("external", True)
        or row.get("derived_question")
    ):
        raise PermissionError()
    # Existing permission covers the selected sentences only.
    allowed = {tuple(u["span"]) for u in plan["actions"]}
    if not row["ranges"] or any(tuple(x) not in allowed for x in row["ranges"]):
        raise PermissionError()
    return compile_slot(
        plan["retained"],
        plan["queries"],
        row["operation"],
        row["ranges"],
        external=True,
        granted=True,
        frozen=plan["frozen"],
    )


def history(st, s, key, namespace):
    runs = []
    for x in st.read(s, namespace + "_trial", key, history=True):
        b = x["body"]
        runs.append(
            {
                "run": x["revision"],
                "method": b["method"],
                "selected": b["selected_id"],
                "reason": b["reason"],
                "at": x["created"],
            }
        )
    items = lambda kind: [x["body"] for x in st.read(s, kind, key, history=True)]
    notes = items(namespace + "_note")
    notes.extend(
        {k: z["body"][k] for k in ("kind", "note", "at", "method")}
        for z in st.read(s, "engine_feedback")
        if z["body"]["task"] == key
    )
    profiles = [
        {
            "strategy": x["name"],
            "revision": x["revision"],
            "paused": x["body"]["paused"],
            "at": x["created"],
        }
        for x in st.read(s, "profile", history=True)
    ]
    return {
        "runs": runs,
        "feedback": notes,
        "profiles": profiles,
        "evaluations": items(namespace + "_judge"),
        "simulations": items(namespace + "_probe"),
    }


def append(st, s, kind, key, body):
    old = st.read(s, kind, key)
    return st.save(s, kind, key, body, old[0]["revision"] if old else 0)


def handle(store, p, *, breakthrough=False):
    from geo.studio import bt2_api

    namespace = "bt2" if breakthrough else "v4"
    selector_version = bt2_api.VERSION if breakthrough else VERSION
    classify = bt2_api.permit if breakthrough else permit
    show = bt2_api.public_view if breakthrough else public_view
    show_candidate = bt2_api.candidate_view if breakthrough else candidate_view
    op = p["action"]
    fields = {
        "run": set(),
        "history": set(),
        "read": {"run"},
        "export": {"run"},
        "handoff": {"run", "index"},
        "paste": {"run", "index", "raw"},
        "full": {"raw"},
        "judge": {"run", "index"},
        "inspect": {"run", "index", "code"},
        "simulate": {"run", "index"},
        "draft": {"run", "index", "base"},
        "feedback": {"run", "index", "note", "kind"},
    }
    if breakthrough:
        fields["assemble"] = {"components"}
        from geo.studio import bt4_review

        fields.update(bt4_review.FIELDS)
    if (
        op not in fields
        or set(p) != {"name", "revision", "action", "space", "task"} | fields[op]
        or type(p["revision"]) is not int
    ):
        raise ValueError("仅支持服务端核验")
    s, key = p["space"], p["task"]
    plan, _ = active(store, p)
    t, qs = plan["retained"], plan["queries"]
    reason = stops(plan)
    semantic = breakthrough and op in bt4_review.FIELDS
    if semantic:
        reviewer(s, p)
        review_body = bt4_review.prepare(plan, p)
        if op in ("semantic_check", "semantic_save"):
            review_body["diff"] = diffs(t, review_body["text"])
    if "run" in p:
        body = fetch(store, s, key, plan, p, namespace)
    if op == "assemble":
        if reason:
            raise PermissionError()
        components = bt2_api.component_ids(p["components"])
    else:
        components = ()
    if "index" in p:
        i = p["index"]
        if type(i) is not int or not 0 <= i < len(body["candidates"]):
            raise ValueError("请选择候选")
        row = body["candidates"][i]
        classify(body, row, op)
        if reason and op in {
            "inspect",
            "handoff",
            "paste",
            "judge",
            "simulate",
            "draft",
        }:
            raise PermissionError()
        meta = {
            "run": p["run"],
            "index": i,
            "method": row["id"],
            "training": False,
            "approved": False,
        }

    def render(text, questions, **options):
        if breakthrough:
            return bt2_api.preview(
                text,
                questions,
                article_id=plan["name"],
                components=components,
                **options,
            )
        return preview(text, questions, **options)

    if op in ("paste", "full"):
        if reason or not plan["external"]:
            raise PermissionError()
        if (
            not isinstance(p["raw"], str)
            or not p["raw"].strip()
            or len(p["raw"]) > 60000
        ):
            raise ValueError("请提供有效内容")
    if op in ("run", "paste", "full", "assemble"):
        if op == "paste":
            handoff(plan, row)
            values = json.loads(p["raw"])
            if not isinstance(values, list) or len(values) != len(row["ranges"]):
                raise ValueError("槽数量不符")
            extra = t
            for j, (a, b) in reversed(list(enumerate(row["ranges"], 1))):
                item = values[j - 1]
                if (
                    not isinstance(item, dict)
                    or set(item) != {"slot", "text"}
                    or type(item["slot"]) is not int
                    or item["slot"] != j
                    or not isinstance(item["text"], str)
                ):
                    raise ValueError("槽身份错误")
                extra = extra[:a] + item["text"] + extra[b:]
            extra = None if extra == t else extra
            result = render(t, qs, frozen=plan["frozen"], extra=extra)
        else:
            result = render(
                t,
                qs,
                extra=p.get("raw"),
                frozen=plan["frozen"] or ([(0, len(t))] if reason else []),
            )
        for v in result["candidates"]:
            v.pop("prompt", None)
            v["diff"] = diffs(t, v["text"])
            try:
                if not v["eligible"] or v.get("derived_question"):
                    raise PermissionError()
                handoff(plan, v)
            except (ValueError, PermissionError):
                v["external"] = False
            else:
                v["external"] = True
        result.update(method=op, reason=reason or result["reason"], training=False)
    if op == "judge":
        if row["text"] == t:
            raise ValueError("请选择有改动的候选")
        evaluation = machine(t, row["text"], qs)
    if op == "simulate":
        measures = simulation(t, row["text"], qs)
        if breakthrough:
            answers = {
                "original": bt2_api.simulated_answers(t, qs, article_id=plan["name"]),
                "candidate": bt2_api.simulated_answers(
                    row["text"], qs, article_id=plan["name"]
                ),
            }
    with store.engine.begin() as db:
        db.execute(sql("LOCK TABLE geo_studio.records IN SHARE ROW EXCLUSIVE MODE"))
        st = store.bind(db)
        current, doc = active(st, p)
        if current != plan:
            raise Conflict()
        if semantic:
            reviewer(s, p)
            return bt4_review.persist(st, p, plan, review_body)
        if "run" in p and fetch(st, s, key, plan, p, namespace) != body:
            raise Conflict()
        if op in ("run", "paste", "full", "assemble"):
            result = json.loads(json.dumps(result, ensure_ascii=False, allow_nan=False))
            previous = st.read(s, namespace + "_trial", key)
            if previous and previous[0]["body"] == result:
                rev = previous[0]["revision"]
            else:
                rev = append(st, s, namespace + "_trial", key, result)
            return {"run": rev, "body": show(result)}
        if op == "history":
            return history(st, s, key, namespace)
        if op in ("read", "export"):
            out = {
                "run": p["run"],
                "body": show(body, metadata_only=op == "export"),
            }
            if op == "export":
                out.update(
                    notice="本机待审研究记录，禁止作为已确认稿",
                )
                if not breakthrough:
                    out["history"] = history(st, s, key, namespace)
            return out
        if op == "inspect":
            if not isinstance(p["code"], str) or len(p["code"]) > 300:
                raise PermissionError()
            reviewer(s, p)
            if (
                body.get("selector_version") != selector_version
                or (
                    bt2_api.level(body, row)
                    if breakthrough
                    else row["qualification"]["level"]
                )
                != 2
            ):
                raise PermissionError()
            append(
                st,
                s,
                namespace + "_inspection",
                key,
                meta | {"scope": "reviewer", "source": plan["source"]},
            )
            return show_candidate(body, row, audited=True)
        if op == "handoff":
            instruction = handoff(plan, row)
            append(
                st,
                s,
                namespace + "_handoff",
                key,
                meta | {"digest": fingerprint(instruction)},
            )
            return {
                "instruction": instruction,
                "example": [
                    {"slot": j, "text": t[a:b]}
                    for j, (a, b) in enumerate(row["ranges"], 1)
                ],
            }
        if op == "draft":
            if (
                reason
                or body.get("selector_version") != selector_version
                or row["text"] == t
                or not row["qualification"]["draft"]
                or not row["wp13"]
                or row["proof"]["state"] != "AUTO_PASS"
                or type(p["base"]) is not int
            ):
                raise PermissionError()
            return change(
                st,
                s,
                plan,
                doc,
                {"action": "revise", "base": p["base"], "text": row["text"]},
                None,
            )
        stamp = datetime.now(UTC).isoformat()
        if op == "judge":
            record = meta | {"evaluation": evaluation}
            if (
                not breakthrough
                and row["id"] == body["selected_id"]
                and all(evaluation["roles"][k]["status"] != "NOT_RUN" for k in "ABC")
            ):
                from geo.studio.v4_lifecycle import review_event

                record["shadow_event"] = review_event(
                    body, evaluation, at=datetime.fromisoformat(stamp)
                )
            kind = namespace + "_judge"
        elif op == "simulate":
            record = meta | {"measures": measures}
            if breakthrough:
                record["answers"] = answers
            kind = namespace + "_probe"
        else:
            if (
                p["kind"] not in ("退回", "保留原文", "复核争议", "实验观测")
                or not isinstance(p["note"], str)
                or not 1 <= len(p["note"].strip()) <= 700
            ):
                raise ValueError("请填写有效意见")
            record = meta | {"note": p["note"].strip(), "kind": p["kind"]}
            kind = namespace + "_note"
            old = [x["body"] for x in st.read(s, kind, key, history=True)]
            for x in old:
                if record == {k: x[k] for k in record}:
                    return x | {"duplicate": True}
        record["at"] = stamp
        append(st, s, kind, key, record)
        return record


def install(app, store):
    @app.post("/api/flow/supervised")
    def supervised(p: dict):
        from geo.studio.bt5_workbench import handle as supervised_handle

        return supervised_handle(store, p)

    @app.post("/api/flow/engine-v4")
    def route(p: dict):
        return handle(store, p)

    @app.post("/api/flow/engine-bt2")
    def breakthrough_route(p: dict):
        return handle(store, p, breakthrough=True)
