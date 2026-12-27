"""Uncredited, no-propensity, version-bound Studio observations."""

from datetime import UTC, datetime

from sqlalchemy import text as sql

from geo.build_strategy import fingerprint
from geo.studio.store import Conflict

KINDS = (
    "保留原文",
    "采纳排版",
    "人工重写",
    "退回",
    "复核争议",
    "拒绝",
    "平台反馈",
    "实验观测",
)


def reduce_ledger(rows, at):
    seen = set()
    out = []
    for row in rows:
        if row["id"] in seen or datetime.fromisoformat(row["at"]) > at:
            continue
        seen.add(row["id"])
        out.append(row)
    return out


def feedback(st, p):
    from geo.studio.flow import document, resources

    if (
        set(p) != {"space", "task", "name", "kind", "note", "revision", "step", "index"}
        or p["kind"] not in KINDS
        or not isinstance(p["note"], str)
        or not 1 <= len(p["note"].strip()) <= 700
        or type(p["step"]) is not int
        or type(p["index"]) is not int
        or p["index"] < 0
    ):
        raise ValueError("请给出版本、处置和原因")
    s, key = p["space"], p["task"]
    with st.engine.begin() as db:
        db.execute(sql("LOCK TABLE geo_studio.records IN SHARE ROW EXCLUSIVE MODE"))
        store = st.bind(db)
        plans = store.read(s, "engine_plan", key)
        if not plans:
            raise PermissionError()
        r = plans[0]["body"]
        if (
            r["name"] != p["name"]
            or r["state"] == "REVOKED"
            or p["revision"] != r["revision"]
            or r["stamp"] != resources(store, s, r["scope"])[2]
        ):
            raise PermissionError()
        row = next(
            (
                z["body"]
                for z in store.read(s, "engine_step", key, history=True)
                if z["revision"] == p["step"]
            ),
            None,
        )
        if not row or p["index"] >= len(row["options"]):
            raise Conflict()
        v = row["options"][p["index"]]
        saved = r["state"] == "SAVED_LAYOUT"
        if p["kind"] == "采纳排版" and (
            not saved or v["status"] != "LAYOUT_ONLY" or r["saved"] != v["text"]
        ):
            raise PermissionError()
        doc = document(store, s, r["name"], r["revision"] + int(saved))
        if doc["text"] != (r["saved"] if saved else r["retained"]):
            raise Conflict()
        observation = p["kind"] in ("平台反馈", "实验观测")
        tier = "UNVERIFIED_OBSERVATION" if observation else "HUMAN_NOTE"
        now = datetime.now(UTC)
        ident = fingerprint(
            str((s, key, p["step"], p["index"], p["kind"], p["note"].strip()))
        )
        event = {
            "id": ident,
            "task": key,
            "step": p["step"],
            "index": p["index"],
            "article_version": r["revision"],
            "source": r["source"],
            "candidate": fingerprint(v["text"]),
            "kind": p["kind"],
            "note": p["note"].strip(),
            "at": now.isoformat(),
            "class_name": tier,
            "propensity": None,
            "actual": None,
            "causal": False,
            "training": False,
            "human_approved": False,
            "semantic_accepted": False,
            "method": v["method"],
            "authorized": False,
        }
        if store.read(s, "engine_feedback", ident):
            return {"id": ident, "duplicate": True, "training": False}
        store.save(s, "engine_feedback", ident, event)
        return {
            "id": ident,
            "duplicate": False,
            "training": False,
            "status": "已登记，未入训",
        }


def install(app, store):
    @app.post("/api/flow/engine-feedback")
    def record(p: dict):
        return feedback(store, p)
