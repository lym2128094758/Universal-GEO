"""Read-only article lab, using the same revision, scope and revocation checks as handoff."""

from sqlalchemy import text as sql

from geo.build_strategy import fingerprint
from geo.studio.engine_delivery import change
from geo.studio.engine_v3_lab import compile_v2, diagnose, experiment, stops
from geo.studio.flow import document, require_resolved_draft, resources
from geo.studio.store import Conflict


def active(st, p):
    s = p["space"]
    k = p["task"]
    record = st.read(s, "engine_plan", k)
    if not record:
        raise PermissionError()
    plan = record[0]["body"]
    if (
        plan["name"] != p["name"]
        or p["revision"] != plan["revision"]
        or plan["state"] != "OPEN"
        or plan["stamp"] != resources(st, s, plan["scope"])[2]
    ):
        raise PermissionError()
    doc = document(st, s, p["name"], p["revision"])
    require_resolved_draft(st, s, p["name"], p["revision"], doc)
    if fingerprint(doc["text"]) != plan["source"]:
        raise Conflict()
    return plan, doc


def handle(store, p):
    op = p["action"]
    k = p["task"]
    s = p["space"]
    if set(p) - {
        "name",
        "space",
        "task",
        "revision",
        "action",
        "mode",
        "width",
        "ids",
        "slots",
        "style",
        "index",
        "run",
        "base",
    }:
        raise ValueError("仅支持服务器计算")
    plan, _ = active(store, p)
    if op == "diagnose":
        diagnosis = diagnose(plan)
    elif op in ("compile", "run") and not store.read(s, "lab_diagnosis", k):
        raise PermissionError()
    if op == "run":
        result = experiment(plan, p["ids"], p["mode"], p["width"])
        result.update(
            mode=p["mode"],
            ids=p["ids"],
            width=p["width"],
            source=plan["source"],
            training=False,
            approved=False,
        )
    with store.engine.begin() as db:
        db.execute(sql("LOCK TABLE geo_studio.records IN SHARE ROW EXCLUSIVE MODE"))
        st = store.bind(db)
        current, doc = active(st, p)
        if current != plan:
            raise Conflict()
        if op == "diagnose":
            if not st.read(s, "lab_diagnosis", k):
                st.save(
                    s, "lab_diagnosis", k, {"source": plan["source"], "version": "R3.1"}
                )
            return diagnosis
        if op == "compile":
            answer = compile_v2(plan, p["ids"], p["slots"], p["style"])
            st.save(
                s,
                "lab_handoff",
                k,
                {"digest": answer["digest"], "ids": p["ids"], "style": p["style"]},
                next((r["revision"] for r in st.read(s, "lab_handoff", k)), 0),
            )
            return answer
        last = st.read(s, "strategy_lab", k)
        if op == "run":
            n = st.save(
                s, "strategy_lab", k, result, last[0]["revision"] if last else 0
            )
            return {"revision": n, "body": result}
        if op == "history":
            return [
                {
                    "revision": x["revision"],
                    "reason": x["body"]["reason"],
                    "count": len(x["body"]["rows"]),
                }
                for x in st.read(s, "strategy_lab", k, history=True)
            ]
        if op not in ("read", "export", "review") or type(p["run"]) is not int:
            raise ValueError("请选择记录")
        rec = next(
            (
                x
                for x in st.read(s, "strategy_lab", k, history=True)
                if x["revision"] == p["run"]
            ),
            None,
        )
        if not rec or rec["body"]["source"] != plan["source"]:
            raise PermissionError()
        if op == "read":
            return rec
        if op == "export":
            return {
                "notice": "本机研究记录，未经人工批准，禁止作为发布稿",
                "original": plan["retained"],
                "queries": plan["queries"],
                "run": rec,
                "diagnosis": diagnose(plan),
            }
        idx = p["index"]
        if (
            type(idx) is not int
            or not 0 <= idx < len(rec["body"]["rows"])
            or stops(plan)
        ):
            raise PermissionError()
        row = rec["body"]["rows"][idx]
        if row["gate"]["shadow"] == "BLOCK" or row["gate"]["wp13"] != "PASS":
            raise PermissionError()
        return change(
            st,
            s,
            plan,
            doc,
            {"action": "revise", "base": p["base"], "text": row["text"]},
            None,
        )


def install(app, store):
    @app.post("/api/flow/strategy-lab")
    def route(p: dict):
        return handle(store, p)
