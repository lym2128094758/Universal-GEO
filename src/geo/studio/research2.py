"""Bounded research predicates and scope projections, isolated from releases."""

import csv
from dataclasses import asdict
from datetime import date
from functools import lru_cache
from statistics import fmean

from geo.build_lifecycle import apply_event, profiles
from geo.build_strategy import catalog
from geo.strategies.predicates import (
    Signal,
    evaluate,
    field_registry,
    validate_predicates,
)
from geo.studio.article import analyze
from geo.studio.flow import active_evidence, digest, document, now
from geo.studio.service import OUT
from geo.studio.store import Conflict

FIELDS = field_registry()
CAT = catalog()
CARDS = {s["strategy_id"]: s for s in CAT["strategies"]}


def simulate(rule, doc, query):
    validate_predicates([rule], FIELDS)
    graph = analyze(doc["text"], query, doc["format"])
    values = {
        k: Signal(len(doc["text"])) for k in ("ctx.char_count", "x_art.char_count")
    }
    for k, spec in FIELDS.items():
        if not spec.feature_id:
            continue
        f = graph["features"][spec.feature_id]
        val = f["value"]
        if spec.component:
            val = val.get(spec.component) if isinstance(val, dict) else None
        values[k] = Signal(
            val, f["status"], f.get("reason"), f.get("extractor_version")
        )
    values["ctx.existing_conclusion"] = Signal("结论：" in doc["text"])
    values["ctx.has_structured_summary"] = Signal("摘要：" in doc["text"])
    trace = []
    verdict = evaluate(rule, values, FIELDS, trace)
    return {
        "result": verdict,
        "trace": [asdict(x) for x in trace],
        "query": query,
        "intent": graph["diagnosis"]["intent"],
    }


def candidate(store, p):
    s = p["space"]
    name = p["title"].strip()
    if not name or len(name) > 72 or name.startswith("STR_CORE_"):
        raise ValueError("请填写独立候选名称")
    doc = document(store, s, p["name"], p["revision"])
    parent = p["parent"]
    requires = set(p.get("requires", []))
    exclude = set(p.get("excludes", []))
    used = requires | {parent}
    if parent in requires or used & exclude or not used | exclude <= CARDS.keys():
        raise ValueError("前置与互斥策略重合或未知")
    conflicts = [
        e
        for e in CAT["relations"]
        if {e["source"], e["target"]} <= used and "CONFLICT" in e["kind"]
    ]
    if any(e["kind"] == "HARD_CONFLICT" for e in conflicts):
        raise ValueError("正式关系中存在硬冲突")
    outcome = simulate(p["rule"], doc, p["query"])
    key = "STR_DISC_" + digest(s, name)[:16]
    body = {
        "candidate_id": key,
        "title": name,
        "parent": parent,
        "rule": p["rule"],
        "requires": sorted(requires),
        "excludes": sorted(exclude),
        "conflicts": conflicts,
        "status": "QUARANTINE",
        "enabled": False,
        "source": digest(doc["text"]),
        "revision": p["revision"],
        "article": p["name"],
        **outcome,
    }
    if p.get("save") is True:
        body["version"] = p["base"] + 1
        store.save(s, "dsl2", key, body, p["base"])
    return body


@lru_cache(maxsize=1)
def historical():
    file = OUT / "01_历史审计/calls.csv"
    if not file.exists():
        return {}
    with file.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    info = {}
    for sid in CARDS:
        group = [
            r
            for r in rows
            if r["strategy"] == sid or r["operation"] in CARDS[sid]["operation_ids"]
        ]
        costs = [float(r["estimated_ink"]) for r in group if r["estimated_ink"]]
        info[sid] = {
            "calls": len(group),
            "mean_estimate": fmean(costs) if costs else None,
            "total_estimate": sum(costs) if costs else None,
            "actual": None,
            "platform_gain": None,
            "traces": [
                {
                    k: r[k]
                    for k in (
                        "pilot",
                        "operation",
                        "classification",
                        "estimated_ink",
                        "verification",
                    )
                }
                for r in group
            ],
        }
    return info


def construct(s, sid, fields):
    f = {
        k: fields[k].strip()
        for k in (
            "platform",
            "product",
            "industry",
            "article_type",
            "intent",
            "model",
            "start",
            "end",
        )
    }
    if not all(f.values()) or not date.fromisoformat(f["start"]) < date.fromisoformat(
        f["end"]
    ):
        raise ValueError("请填写全部范围和日期，结束日不计入")
    f["version"] = CARDS[sid]["version"]
    key = digest(s, sid, f)
    profile = next(a for a in profiles(key) if a["strategy_id"] == sid)
    profile.update(
        valid_from=f["start"] + "T00:00:00+08:00",
        valid_until=f["end"] + "T00:00:00+08:00",
        model_version=f["model"],
        platform_version=f["product"],
        stale_days=60,
    )
    return key, {"fields": f, "profile": profile}


def rescan(store, s, key, body, rev, event):
    updated = {**body, "profile": apply_event(body["profile"], event)}
    store.save(s, "scope2", key, updated, rev)
    return updated


def refresh_scopes(store, space, revoked=None):
    for row in store.read(space, "scope2"):
        body = row["body"]
        if revoked and revoked not in body.get("sources", []):
            continue
        try:
            rescan(
                store,
                space,
                row["name"],
                body,
                row["revision"],
                {"type": "scan", "evidence_revoked": bool(revoked)},
            )
        except Conflict:
            continue


def install(app, store):
    @app.get("/api/research2/scope-options")
    def scope_options(space: str):
        if not store.read("_", "project", space):
            raise PermissionError()
        return store.rows(
            """SELECT DISTINCT ON (name) name AS key,
                      body->'fields'->>'platform' AS platform,
                      body->'fields'->>'product' AS product,
                      body->'profile'->>'name' AS label
               FROM geo_studio.records WHERE space=:space AND kind='scope2'
               ORDER BY name, revision DESC""",
            space=space,
        )

    @app.get("/api/research2")
    def research(space: str):
        if not store.read("_", "project", space):
            raise PermissionError()
        cases = []
        for run in store.read(space, "flow_run"):
            for row in run["body"]["rounds"] + run["body"]["rejected"]:
                cases.append(
                    {
                        "strategy": row["strategy"],
                        "operation": row["operation"],
                        "article": run["body"]["name"],
                        "verdict": row["verdict"],
                        "gain": row["reward"]["local_gain"],
                        "issues": [x["code"] for x in row["issues"]],
                        "experiment": run["body"]["experiment_id"],
                    }
                )
        return {
            "fields": {k: asdict(f) for k, f in FIELDS.items()},
            "catalog": store.read(space, "dsl2", history=True),
            "scopes": store.read(space, "scope2"),
            "cases": cases,
            "historical": historical(),
        }

    @app.post("/api/research2/dsl")
    def check(p: dict):
        return candidate(store, p)

    @app.post("/api/research2/compile")
    def compile_strategy(p: dict):
        from geo.studio.flow import resources
        from geo.studio.sdk4 import inspect_candidate

        space = p["space"]
        if not store.read("_", "project", space):
            raise PermissionError()
        doc = document(store, space, p["name"], p["revision"])
        key = p.get("scope_id", "")
        facts, paused, _ = resources(store, space, key)
        scope = store.read(space, "scope2", key)[0]["body"]["fields"] if key else {}
        peers = [
            r
            for r in store.read(space, "dsl2")
            if r["body"]["title"] != p["spec"]["title"]
        ]
        return inspect_candidate(
            p["spec"],
            doc,
            p["query"],
            peers[:256],
            scope=scope,
            facts=facts,
            tenant=space,
            paused=paused,
        )

    @app.post("/api/research2/scope")
    def scope(p: dict):
        s = p["space"]
        if not store.read("_", "project", s):
            raise PermissionError()
        action = p["action"]
        if action == "create":
            key, body = construct(s, p["strategy"], p["fields"])
            requested = p.get("sources", [])
            if not isinstance(requested, list) or any(
                not isinstance(x, str) for x in requested
            ):
                raise ValueError("请选择来源名称列表")
            body["sources"] = sorted({x.strip() for x in requested if x.strip()})
            if not body["sources"]:
                return rescan(store, s, key, body, 0, {"type": "scan"})
            # Keep source selection and the scope insert in one transaction.
            from sqlalchemy import text as sql

            with store.engine.begin() as db:
                db.execute(
                    sql("LOCK TABLE geo_studio.records IN SHARE ROW EXCLUSIVE MODE")
                )
                locked = store.bind(db)
                today = date.today().isoformat()
                _, _, sources = active_evidence(locked, s, key, today)
                if not set(body["sources"]) <= sources:
                    raise ValueError("含未授权、未审核、已撤销、冲突或不适用的来源")
                return rescan(locked, s, key, body, 0, {"type": "scan"})
        key = p["key"]
        row = store.read(s, "scope2", key)[0]
        data = row["body"]
        e = {"type": "scan"}
        if action == "review":
            e = {
                "type": "review",
                "ticket_id": p["ticket"],
                "decision": p["decision"],
                "actor": "local",
                "reason": p["reason"],
            }
        elif action == "scan":
            e.update(
                {
                    k: v
                    for k, v in p.get("signals", {}).items()
                    if k
                    in (
                        "reference",
                        "observed",
                        "fact_risk",
                        "platform_version",
                        "model_version",
                        "evidence_revoked",
                        "distribution_shift",
                        "industry_shift",
                        "intent_shift",
                    )
                }
            )
        elif action == "loss":
            observations = p["losses"]
            if not 3 <= len(observations) <= 500 or not all(
                type(v) in (int, float) for v in observations
            ):
                raise ValueError("至少三条研究区测量值")
            data = {**data, "research_losses": observations, "recorded": now()}
            if min(observations[-3:]) > 0:
                e = {
                    "type": "pause",
                    "actor": "research",
                    "reason": "连续三次研究损失，仅本作用域隔离",
                }
        elif action == "revalidate":
            e = {
                "type": "request",
                "actor": "local",
                "reason": p["reason"],
                "target": "S3_NOVELTY_AUDIT",
            }
        else:
            raise ValueError("未知事件")
        return rescan(store, s, key, data, p["base"], e)
