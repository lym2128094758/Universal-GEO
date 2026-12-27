"""Studio review and manual observation routes. No automatic semantic acceptance."""

import base64
import os
import re
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from threading import Event
from time import monotonic
from uuid import uuid4

from sqlalchemy import text as sql

from geo.build_lab.mvp_engine import profile, prompt, proxy, retrieve
from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.build_verify.nli import OfflineNLI
from geo.studio import models8
from geo.studio.mvp_drafts import bound_drafts
from geo.studio.mvp_platform import SCOPE, SITES, ingest, recommend, tasks
from geo.studio.mvp_publish import inspect_page, track
from geo.studio.rd4_generation import infer
from geo.studio.rd4_workbench import eligible, strict
from geo.studio.store import Conflict


def conflicts(t):
    times = {}
    for k, v in re.findall(r"([一-龥]{2,16}的开放时间)(?:为|是)([^。]+)。", t):
        times.setdefault(k, set()).add(v)
    return [k for k, v in times.items() if len(v) > 1]


def layout(doc, qs, paused):
    s = doc["text"]
    if conflicts(s):
        return None
    if doc["frozen"] or paused or re.search(r"[\x60<>|*_\[\]~]|(?m:^[>\-+])", s):
        return None
    for m in re.finditer(r"(?<=[。])(?=[\u4e00-\u9fff])", s):
        i = m.start()
        if s[s.rfind("\n", 0, i) + 1 : i].startswith("#"):
            continue
        b = s[:i] + "\n\n" + s[i:]
        patch = {"start": i, "end": i, "before": "", "after": "\n\n"}
        check = verify(s, b, queries=qs, source_sha256=fingerprint(s), patches=[patch])
        if check["status"] == "PASS":
            return {
                "text": b,
                "status": "PASS",
                "review": check,
                "patch": patch,
                "authorized_for_save": False,
            }
        break
    return None


def assess(doc, ctx, call, nli):
    t = doc["text"]
    qs = ctx["queries"]
    if len(qs) < 2 or len(qs) > 6 or len(t) > 60000:
        raise ValueError("请提供 2 至 6 个问题，文章上限六万字")
    report = bound_drafts(
        t,
        qs,
        call,
        nli,
        doc["format"],
        doc["frozen"],
        ctx["paused"],
        False,
        strict_slots=True,
    )
    choices = report["drafts"]
    report["conflicts"] = conflicts(t)
    if report["conflicts"]:
        for item in choices.values():
            if "patch" in item:
                item["status"] = "BLOCKED"
                item.setdefault("locks", []).append("SOURCE_TIME_CONFLICT")
    if report["status"] == "PLANNED" and (v := layout(doc, qs, ctx["paused"])):
        choices["layout"] = v
    cache = {}

    def probe(body):
        scores = []
        for k in ("GE-01", "GE-02"):
            for q in qs:
                cfg = profile(k, competitor_count=0, budget=120)
                parts = {
                    f"T{i}": s for i, s in enumerate(body.split("\n\n")) if s.strip()
                }
                r = retrieve(cfg, q, parts)
                key = prompt(q, r)
                if key not in cache:
                    answer = call("answer", key, 145)
                    try:
                        vals = (
                            strict(answer["raw"]) if answer["finish"] == "stop" else {}
                        )
                        quote = vals.get("quote")
                        valid = bool(
                            isinstance(quote, str)
                            and quote
                            and quote in r["parts"].get(vals.get("source"), "")
                        )
                    except (ValueError, AttributeError, TypeError, RecursionError):
                        valid = False
                    cache[key] = {"trace": answer, "literal": valid}
                scores.append(
                    dict(
                        engine=k,
                        question=q,
                        coverage=round(proxy(q, r), 5),
                        snapshot=r,
                        **cache[key],
                    )
                )
        return scores

    base = probe(t) if report["status"] == "PLANNED" else []
    for v in choices.values():
        if "text" not in v:
            continue
        v["probes"] = probe(v["text"])
        v["delta"] = [
            round(b["coverage"] - a["coverage"], 5)
            for a, b in zip(base, v["probes"], strict=True)
        ]
    return report | {
        "baseline": base,
        "answer_calls": len(cache),
        "decision": "保留原稿",
        "revision": ctx["revision"],
        "name": ctx["name"],
        "scope": ctx["scope"],
        "stamp": ctx["stamp"],
        "queries": qs,
        "run": ctx["execution_id"],
    }


def local(doc, ctx):
    deadline = monotonic() + 420
    cancel = Event()
    path = Path.home() / ".cache/universal-geo/nli-mdeberta-b5113eb"
    pins = {
        "model.onnx": "18307c3bcb5d896a624c077af061b259d341829f3d13c8b3d49a044e28d4fe6a",  # pragma: allowlist secret - verified public NLI file SHA256
        "tokenizer.json": "e23095eb61ba944c7be3a5d3e8ec19e37ce7ced0daa03550bde03e83c21b3f8a",  # pragma: allowlist secret - verified public NLI file SHA256
        "config.json": "bc7b85f164a17c1b007d87fb99d3676f4a4d2e6511d2288dd3f5334dc0f34e6b",  # pragma: allowlist secret - verified public NLI file SHA256
    }
    file = os.getenv("GEO_MVP_SMALL_MODEL")
    artifact = (
        models8.LocalChatArtifact(
            Path(file),
            "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",  # pragma: allowlist secret - public model SHA256
            "Qwen2.5 1.5B Q4_K_M",
        )
        if file
        else None
    )  # pragma: allowlist secret - pinned public model SHA256
    with models8.service._lease(deadline, cancel):
        models8.service._release()
        for k, h in pins.items():
            models8._verify(path / k, h, deadline, cancel)
        judge = OfflineNLI(path)
        with models8._local_chat_session(
            deadline, cancel, context_size=4096, artifact=artifact
        ) as (client, backend):

            def call(k, p, n):
                return infer(client, k, p, n) | {"backend": dict(backend)}

            return assess(doc, ctx, call, judge)


def decide(store, p):
    from geo.studio.flow import document, require_resolved_draft, resources

    s = p["space"]
    key = p["run"]
    op = p["action"]
    with store.engine.begin() as db:
        db.execute(sql("LOCK TABLE geo_studio.records IN SHARE ROW EXCLUSIVE MODE"))
        st = store.bind(db)
        rows = st.read(s, "mvp_run", key)
        if not rows:
            raise PermissionError()
        r = rows[0]["body"]
        history = st.read(s, "mvp_decision", key)
        previous = history[0]["body"] if history else None
        rev = r["revision"]
        name = r["name"]
        if op == "restore":
            if not previous or previous["action"] != "accept":
                raise PermissionError()
            rev += 1
        elif previous and previous["action"] != "review":
            raise Conflict("已处置")
        if p["revision"] != rev:
            raise Conflict("版本已变更")
        doc = document(st, s, name, rev)
        require_resolved_draft(st, s, name, rev, doc)
        _, paused, stamp = resources(st, s, r["scope"])
        if stamp != r["stamp"] and op not in ("retain", "restore"):
            raise Conflict("授权或策略已变化")
        method = p.get("method", "")
        v = r["drafts"].get(method, {})
        if op == "review":
            if previous or v.get("status") != "REVIEW_REQUIRED":
                raise PermissionError()
        elif op == "accept":
            if (
                method != "layout"
                or p.get("confirm") is not True
                or v.get("status") != "PASS"
                or previous
            ):
                raise PermissionError()
            expected = layout(doc, r["queries"], paused)
            if (
                not expected
                or v["text"] != expected["text"]
                or doc["text"] != r["retained"]
            ):
                raise PermissionError()
            rev = st.save(
                s,
                "article",
                name,
                doc
                | {
                    "text": v["text"],
                    "queries": r["queries"],
                    "query": r["queries"][0],
                },
                rev,
            )
        elif op == "restore":
            if doc["text"] != r["drafts"]["layout"]["text"] or doc["frozen"]:
                raise Conflict("稿件已变化")
            original = next(
                x["body"]
                for x in st.read(s, "article", name, history=True)
                if x["revision"] == r["revision"]
            )
            if original["text"] != r["retained"]:
                raise Conflict("原始版本不一致")
            rev = st.save(s, "article", name, original, rev)
        elif op != "retain":
            raise ValueError("未知操作")
        decision = {
            "action": op,
            "revision": rev,
            "method": method,
            "note": str(p.get("note", ""))[:500],
            "at": datetime.now(UTC).isoformat(),
            "training": False,
        }
        st.save(s, "mvp_decision", key, decision, len(history))
        return decision


def install(app, store):
    from geo.studio.flow import digest, document, resources, start

    @app.post("/api/flow/mvp")
    def run(p: dict):
        s = p["space"]
        ctx, doc = start(
            store,
            s,
            p["name"],
            p["revision"],
            p["queries"],
            [],
            "GREEDY",
            1,
            scope=p.get("scope", ""),
        )
        qs = ctx["queries"]
        if not 2 <= len(qs) <= 6 or len(doc["text"]) > 60000:
            raise ValueError("文章或问题超限")
        diag = eligible(doc["text"], qs, doc["format"], doc["frozen"])
        scopes = p.get("scopes", [])
        if any(x.get("platform") not in SITES for x in scopes):
            raise ValueError("平台")
        scopes = [
            x | {"strategy": diag["strategy"], "operation": diag["operation"]}
            for x in scopes
        ]
        data = [x["body"] for x in store.read(s, "mvp_obs")]
        platform = recommend(data, scopes, p.get("weights", []), datetime.now(UTC))
        if doc["frozen"] or not diag["choices"] or diag["strategy"] in ctx["paused"]:
            r = assess(doc, ctx, None, None)
        else:
            r = local(doc, ctx)
        r["platform"] = platform
        r["requested_scopes"] = scopes
        document(store, s, p["name"], p["revision"])
        if resources(store, s, ctx["scope"])[2] != ctx["stamp"]:
            raise Conflict("策略已变化")
        store.save(s, "mvp_run", r["run"], r)
        return r

    @app.post("/api/flow/mvp-decision")
    def decision(p: dict):
        return decide(store, p)

    @app.post("/api/flow/mvp-record")
    def record(p: dict):
        s = p["space"]
        if not s or not store.read("_", "project", s):
            raise PermissionError()
        now = datetime.now(UTC)
        kind = p["kind"]
        if kind == "history":
            return {
                k: store.read(s, "mvp_" + k, history=True)
                for k in ("obs", "post", "decision")
            }
        if kind == "reopen":
            r = store.read(s, "mvp_run", p["run"])
            if not r:
                raise PermissionError()
            return r[0]["body"]
        if kind == "observe":
            blob = base64.b64decode(p["data"], validate=True)
            rows = ingest(blob, p["format"], now)
            with store.engine.begin() as db:
                st = store.bind(db)
                for r in rows:
                    k = digest(
                        {
                            key: r[key]
                            for key in (
                                *SCOPE,
                                "session",
                                "observed_at",
                                "query",
                                "answer",
                            )
                        }
                    )
                    st.save(s, "mvp_obs", k, r)
            return {"saved": len(rows)}
        if kind == "post":
            body = track(p["record"], now)
            store.save(s, "mvp_post", str(uuid4()), body)
            return body
        if kind == "schedule":
            return {"manual": tasks(now.date(), p["cycle"], p["platform"])}
        if kind == "inspect":
            doc = document(store, s, p["name"], p["revision"])
            opts = p.get("snapshot", {})
            html = opts.pop("html", None)
            return inspect_page(
                opts.pop("url", "https://example.org/preview"),
                html or "<article>" + escape(doc["text"]) + "</article>",
                **opts,
            ) | {"article_revision": p["revision"], "preview": not html}
        raise ValueError("登记类型")
