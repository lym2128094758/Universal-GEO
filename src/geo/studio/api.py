"""Single-user loopback app. Separate from the production API and permissions."""

import base64
import json
import logging
import shutil
import threading
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from hashlib import sha256
from pathlib import Path
from time import monotonic
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text as sql
from sqlalchemy.exc import DBAPIError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from starlette.middleware.trustedhost import TrustedHostMiddleware

from geo.build_lifecycle import apply_event, profiles, scan_space, schedule
from geo.build_planning import ALGORITHMS
from geo.build_strategy import catalog, execute, fingerprint
from geo.infrastructure.db.session import create_db_engine, database_url
from geo.studio.article import (
    IMPORT_TOO_LARGE,
    MAX_ARTICLE_IMPORT_BYTES,
    analyze,
    check_frozen,
    checked_span,
    project_evidence,
    read_document,
    timeline,
)
from geo.studio.gateway import catalogue
from geo.studio.observe import MODES, PLATFORMS, PRODUCTS, load_answers, trend
from geo.studio.service import (
    JOBS,
    ROOT,
    dispatch,
    generate,
    overview,
    seed,
    snapshot_store,
    solve,
)
from geo.studio.store import Conflict, PendingWrite, Store, transient

WEB = Path(__file__).parent / "web"


def guarded(store, space, body, operation="OP_01A"):
    if not space or not store.read("_", "project", space):
        raise ValueError("请指定项目")
    ops = {o["operation_id"]: o for o in catalog()["operations"]}
    if operation not in ops:
        raise ValueError("无效操作")
    ids = {
        ops[operation]["parent_strategy_id"],
        *(ops[k]["parent_strategy_id"] for k in ops[operation]["predecessors"]),
    }
    for r in store.read(space, "profile"):
        if r["name"] in ids and r["body"]["paused"]:
            raise PermissionError("策略风险暂停，需独立复核")
    row = store.read(space, "article", body["name"])
    if row:
        current = row[0]
        if (
            body.get("revision") != current["revision"]
            or body["text"] != current["body"]["text"]
        ):
            raise Conflict("save revision before execution")
        check_frozen(current["body"]["text"], current["body"]["frozen"])
        return {
            **body,
            "frozen": current["body"]["frozen"],
            "format": current["body"]["format"],
        }
    if body.get("revision"):
        raise Conflict("missing revision")
    check_frozen(body["text"], body.get("frozen", []))
    return body


def run_loop(store, stop, scheduler=False):
    due = 0

    def handle(job, pulse):
        if job["kind"].startswith("lab2_"):
            from geo.studio.lab2 import dispatch2

            return dispatch2(store, job, pulse)
        if job["kind"] == "lifecycle":
            pulse({"phase": "scan"})
            from geo.studio.monitor7 import scheduled
            from geo.studio.research2 import refresh_scopes

            def scan(writer):
                space = job["space"]
                scheduled(writer, space, datetime.now(UTC))
                refresh_scopes(writer, space)
                return scan_space(writer, space)

            return PendingWrite(scan)
        if job["kind"] == "optimize":
            job = {**job, "payload": guarded(store, job["space"], job["payload"])}
        return dispatch(job, pulse)

    delay = 1
    while not stop.is_set():
        try:
            if scheduler and monotonic() >= due:
                for project in store.read("_", "project"):
                    schedule(store, project["name"], datetime.now(UTC))
                due = monotonic() + 60
            if not store.run_one(handle):
                stop.wait(0.65)
            delay = 1
        except (DBAPIError, PoolTimeout) as error:
            if not transient(error):
                raise
            logging.getLogger(__name__).warning(
                "Studio database unavailable, retry in %d seconds", delay
            )
            stop.wait(delay)
            delay = min(30, delay * 2)


def save_article_and_check_draft(store, space, name, body, payload, base):
    """Keep the draft revision check and article write in the same transaction."""
    expected = payload.get("draft_base")
    if "draft_base" in payload and (type(expected) is not int or expected < 0):
        raise ValueError("无效草稿序号")
    with store.engine.begin() as db:
        db.execute(sql("LOCK TABLE geo_studio.records IN SHARE ROW EXCLUSIVE MODE"))
        writer = store.bind(db)
        rows = writer.read(space, "draft", name)
        revision = rows[0]["revision"] if rows else 0
        if expected is not None:
            if expected != revision:
                raise Conflict("draft changed before article save")
        elif rows:
            # A legacy client can submit a verbatim copy, never hide later edits.
            draft = rows[0]["body"]
            fields = ("text", "query", "queries", "format", "frozen", "origin")
            if draft.get("revision") != 0 or any(
                body.get(k) != draft.get(k) for k in fields
            ):
                raise Conflict("new draft version required")
        return writer.save(space, "article", name, body, base)


def studio(engine=None, workers=2):
    engine = engine or create_db_engine(database_url())
    store = Store(engine)

    @asynccontextmanager
    async def lifespan(_):
        seed(store)
        stop = threading.Event()
        pool = [
            threading.Thread(target=run_loop, args=(store, stop, idx == 0), daemon=True)
            for idx in range(workers)
        ]
        for thread in pool:
            thread.start()
        yield
        stop.set()
        for thread in pool:
            thread.join(2)

    app = FastAPI(
        title="Universal GEO Studio", lifespan=lifespan, docs_url=None, redoc_url=None
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def local(request: Request, call_next):
        if request.method == "POST" and (
            request.headers.get("content-type", "").split(";")[0] != "application/json"
            or request.headers.get("origin")
            not in (None, "http://" + request.headers["host"])
        ):
            return JSONResponse({"detail": "local JSON only"}, 403)
        if int(request.headers.get("content-length", 0)) > 18_000_000:
            return JSONResponse({"detail": "文件过大"}, 413)
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            }
        )
        return response

    @app.exception_handler(Conflict)
    async def conflict(_, exc):
        return JSONResponse({"detail": "版本或任务状态已改变，请刷新"}, 409)

    @app.exception_handler(PermissionError)
    async def denied(_, exc):
        return JSONResponse({"detail": "缺少授权或策略已暂停"}, 403)

    @app.exception_handler(ValueError)
    async def invalid(_, exc):
        return JSONResponse({"detail": str(exc)[:180]}, 422)

    @app.exception_handler(KeyError)
    @app.exception_handler(TypeError)
    @app.exception_handler(AttributeError)
    @app.exception_handler(IndexError)
    async def missing(_, exc):
        return JSONResponse({"detail": "请求结构不完整"}, 422)

    @app.get("/")
    def index():
        return FileResponse(WEB / "index.html")

    app.mount("/static", StaticFiles(directory=WEB), name="web")

    @app.get("/api/bootstrap")
    def bootstrap():
        from geo.build_lab import default_config

        return {
            "projects": store.read("_", "project"),
            "algorithms": ALGORITHMS,
            "import_max_bytes": MAX_ARTICLE_IMPORT_BYTES,
            "platforms": PLATFORMS,
            "modes": MODES,
            "products": PRODUCTS,
            "catalog": catalog(),
            "models": catalogue(),
            "tasks": JOBS,
            "experiment": default_config(),
            "dense": json.loads(
                (WEB.parents[3] / "configs/studio_lab_dense.json").read_bytes()
            ),
            "fixed": json.loads(
                (WEB.parents[3] / "configs/studio_lab_fixed.json").read_bytes()
            ),
        }

    @app.post("/api/validate")
    def validate(p: dict):
        from geo.build_lab import default_config
        from geo.build_lab.contracts import Experiment
        from geo.build_lab.imported import Imported

        if p.get("environment") in ("E4", "E5", "E6"):
            model = Imported.model_validate(p)
        else:
            if p.get("dataset") == "demo" and "families" not in p:
                p = default_config() | p
            model = Experiment.model_validate(p)
        return {"validated": model.version}

    @app.post("/api/projects")
    def project(p: dict):
        name = p["name"].strip()
        if name == "_" or not name or len(name) > 80:
            raise ValueError("无效项目名称")
        return store.save(
            "_",
            "project",
            name,
            {"client": p.get("client", ""), "description": p.get("description", "")},
            p.get("base", 0),
        )

    def check(space):
        if not space or not store.read("_", "project", space):
            raise HTTPException(404, "项目不存在")

    @app.get("/api/project")
    def content(space: str):
        check(space)
        obs = [v["body"] for v in store.read(space, "observation")]
        facts = project_evidence(
            store.read(space, "knowledge", history=True), date.today().isoformat()
        )
        return {
            "articles": store.read(space, "article"),
            "new_drafts": store.rows(
                """SELECT name,revision,created,body->>'format' AS format,
                    length(body->>'text') AS characters
                    FROM (SELECT DISTINCT ON (name) name,revision,created,body
                      FROM geo_studio.records WHERE space=:s AND kind='draft'
                      ORDER BY name,revision DESC) d
                    WHERE d.body->'revision'='0'::jsonb AND NOT EXISTS (
                       SELECT 1 FROM geo_studio.records a
                       WHERE a.space=:s AND a.kind='article' AND a.name=d.name)
                    ORDER BY created DESC,name""",
                s=space,
            ),
            "reviews": store.read(space, "review"),
            "observations": obs,
            "trends": trend(obs),
            "facts": facts,
            "settings": store.read(space, "settings"),
        }

    @app.get("/api/versions")
    def versions(space: str, name: str):
        check(space)
        return store.read(space, "article", name, True)

    @app.post("/api/save")
    def save(p: dict):
        s = p["space"]
        check(s)
        kind = p["kind"]
        body = p["body"]
        if kind not in ("article", "knowledge", "review", "settings"):
            raise PermissionError()
        if kind == "article":
            if (
                body.get("format") not in ("text", "markdown", "html")
                or not isinstance(body.get("frozen"), list)
                or body.get("name") != p["name"]
            ):
                raise ValueError("文章名称、格式或冻结范围无效")
            if not body["text"].strip() or len(body["text"]) > 500000:
                raise ValueError("请输入文章正文")
            check_frozen(body["text"], body["frozen"])
            if "origin" in body:
                from geo.studio.objects27 import checked_origin

                body["origin"] = checked_origin(ROOT, s, body["origin"])
        if kind == "knowledge":
            for flag in ("exclusive", "redacted"):
                if flag in body and (
                    type(body[flag]) is not bool
                    or body[flag]
                    and body.get("attribute") != "tier_AB_unique_fact"
                ):
                    raise ValueError("独家和脱敏标记仅适用于独家事实")
            for field in (
                "source",
                "id",
                "subject",
                "attribute",
                "recorded",
                "version",
            ):
                if not isinstance(body.get(field), str) or not body[field].strip():
                    raise ValueError("请填写资料、主体、属性与版本")
            if "span" in body and not body.get("revoked"):
                checked_span(body.get("source_text"), body["span"])
            timeline([body], body["recorded"])
        if kind == "settings":
            body = {k: body[k] for k in ("provider", "model", "version", "reasoning")}
        if kind == "review":
            if not body["reason"].strip():
                raise ValueError("请填写裁决原因")
            body = {**body, "publication": False}
        if kind == "article":
            base = p.get("base", 0)
            if type(base) is not int or base < 0:
                raise ValueError("无效文章版本")
            if base == 0 or "draft_base" in p:
                return save_article_and_check_draft(store, s, p["name"], body, p, base)
        revision = store.save(s, kind, p["name"], body, p.get("base", 0))
        if kind == "knowledge" and body.get("revoked"):
            from geo.studio.monitor7 import scheduled
            from geo.studio.research2 import refresh_scopes

            scheduled(store, s, datetime.now(UTC), revoked=body["source"])
            refresh_scopes(store, s, body["source"])
        return revision

    @app.post("/api/import")
    def ingest(p: dict):
        check(p["space"])
        encoded_data = p["data"]
        if not isinstance(encoded_data, str):
            raise HTTPException(422, "导入数据编码无效")
        if len(encoded_data) > 4 * ((MAX_ARTICLE_IMPORT_BYTES + 2) // 3):
            raise ValueError(IMPORT_TOO_LARGE)
        try:
            raw = base64.b64decode(encoded_data, validate=True)
        except ValueError as exc:
            raise ValueError("导入数据编码无效") from exc
        doc = read_document(raw, p["format"])
        from geo.studio.objects27 import persist

        try:
            persist(ROOT, p["space"], raw, doc["origin"]["sha256"])
        except OSError as exc:
            raise ValueError("原件未能完整保存，请检查本机存储空间与文件权限") from exc
        return doc

    @app.post("/api/evidence")
    def evidence(p: dict):
        check(p["space"])
        records = [
            r["body"]
            for r in sorted(
                store.read(p["space"], "knowledge", history=True),
                key=lambda row: row["created"],
            )
        ]
        return timeline(records, p["cutoff"])

    @app.post("/api/diagnose")
    def diagnose(p: dict):
        return analyze(p["text"], p.get("query", ""), p.get("format", "markdown"))

    @app.post("/api/deep3")
    def deep_diagnosis(p: dict):
        from geo.studio.deep3 import diagnose as inspect_document
        from geo.studio.flow import active_evidence, document

        slots = None
        fmt = p.get("format", "markdown")
        if "revision" in p:
            space, name, revision = p["space"], p["name"], p["revision"]
            if type(revision) is not int or revision < 1:
                raise ValueError("无效文章版本")
            doc = document(store, space, name, revision)
            scope = p.get("scope", "")
            if scope and not store.read(space, "scope2", scope):
                raise ValueError("无此研究作用域")
            _, slots, _ = active_evidence(store, space, scope, date.today().isoformat())
            text, fmt = doc["text"], doc["format"]
        else:
            text = p["text"]
        return inspect_document(
            text,
            p.get("queries", []),
            fmt=fmt,
            industry=p.get("industry", "通用"),
            glossary=p.get("glossary"),
            article_slots=slots,
        )

    @app.post("/api/plan")
    def decision(p: dict):
        return solve(guarded(store, p["space"], p))

    @app.post("/api/preview")
    def edit(p: dict):
        return generate(guarded(store, p["space"], p))

    @app.post("/api/operation")
    def operation(p: dict):
        key = p["operation"]
        data = guarded(store, p["space"], p, key)
        if data.get("format") not in ("markdown", "text"):
            raise ValueError("仅对可定位的文本执行")
        if key == "OP_01A":
            return generate({**data, "mode": "A"})
        # Do not accept browser-supplied fact grants, prior operations, model replies or trigger flags.
        payload = {
            k: data[k]
            for k in ("text", "frozen", "query", "target", "start", "term")
            if k in data
        }
        payload.update(tenant=p["space"], version=fingerprint(data["text"]))
        return execute(key, payload)

    @app.post("/api/verify")
    def verify_candidate(p: dict):
        from geo.build_verify import verify

        source = p["text"]
        frozen = p.get("frozen", [])
        digest = p.get("source_sha256")
        queries = ()
        if p.get("revision"):
            check(p["space"])
            rows = store.read(p["space"], "article", p["name"], True)
            entry = next((r for r in rows if r["revision"] == p["revision"]), None)
            if not entry or entry["body"]["text"] != source:
                raise Conflict("source changed")
            digest = sha256(source.encode()).hexdigest()
            frozen = entry["body"]["frozen"]
            saved_queries = entry["body"].get("queries")
            if isinstance(saved_queries, list):
                queries = tuple(q for q in saved_queries if isinstance(q, str))
            if isinstance(query := entry["body"].get("query"), str):
                queries += (query,)
        check_frozen(source, frozen)
        return verify(
            source,
            p["candidate"],
            frozen=frozen,
            source_sha256=digest,
            patches=p.get("patches"),
            queries=queries,
        )

    @app.get("/api/history")
    def archived():
        return overview()

    @app.post("/api/observe")
    def observe(p: dict):
        check(p["space"])
        batch = load_answers(p["content"], p["format"], p["meta"])
        added = 0
        for item in batch:
            try:
                store.save(p["space"], "observation", item["sha256"], item)
                added += 1
            except Conflict:
                continue
        return {"added": added, "duplicates": len(batch) - added}

    @app.get("/api/lifecycle")
    def life(space: str):
        check(space)
        existing = {e["name"]: e for e in store.read(space, "profile")}
        return [
            existing.get(p["strategy_id"], {"body": p, "revision": 0})
            for p in profiles(scope=space)
        ]

    @app.post("/api/lifecycle")
    def lifecycle(p: dict):
        event = p["event"]
        if event["type"] not in ("scan", "pause", "review"):
            raise PermissionError()
        entry = next(
            (x for x in life(p["space"]) if x["body"]["strategy_id"] == p["id"]), None
        )
        if not entry:
            raise ValueError("无此策略")
        safe = {
            k: v
            for k, v in event.items()
            if k in ("type", "ticket_id", "decision", "reason")
        }
        body = apply_event(entry["body"], {**safe, "actor": "local-reviewer"})
        return store.save(p["space"], "profile", p["id"], body, p["base"])

    @app.post("/api/jobs")
    def enqueue(p: dict):
        check(p["space"])
        if p["kind"] not in JOBS:
            raise ValueError("未知任务")
        return store.enqueue(
            p["space"],
            p["kind"],
            p["payload"],
            p.get("key") or str(uuid4()),
            int(p.get("priority", 0)),
        )

    @app.get("/api/jobs")
    def jobs(space: str):
        check(space)
        return store.rows(
            """SELECT id,kind,status,attempt,priority,created,updated,error,checkpoint
        FROM geo_studio.jobs WHERE space=:s ORDER BY created DESC LIMIT 100""",
            s=space,
        )

    @app.get("/api/jobs/{job}")
    def detail(space: str, job: UUID):
        check(space)
        row = store.rows(
            "SELECT * FROM geo_studio.jobs WHERE space=:s AND id=:i", s=space, i=job
        )
        if not row:
            raise HTTPException(404)
        return {
            **row[0],
            "events": store.rows(
                "SELECT * FROM geo_studio.events WHERE job=:i ORDER BY seq", i=job
            ),
        }

    @app.post("/api/jobs/{job}/{action}")
    def control(job: UUID, action: str, p: dict):
        check(p["space"])
        if action not in ("pause", "cancel", "resume", "retry"):
            raise ValueError("invalid command")
        store.control(p["space"], job, action)
        return {"id": job}

    @app.post("/api/backup")
    def backup(p: dict):
        check(p["space"])
        return snapshot_store(store, p["space"])

    @app.get("/api/system")
    def health():
        status = store.rows("""SELECT current_database() AS db, current_setting('server_version') AS pg,
           (SELECT extversion FROM pg_extension WHERE extname='vector') AS vector,
           pg_database_size(current_database()) AS bytes, version_num FROM alembic_version""")[
            0
        ]
        return {
            **status,
            "workers": workers,
            "external": False,
            "free": shutil.disk_usage(Path.cwd()).free,
            "backups": len(list((ROOT / "backups").glob("*.zip"))),
        }

    from geo.studio import dr2, flow, lab2, local8, monitor7, obs2, research2, review2

    flow.install(app, store, root=ROOT)
    for module in (research2, review2, lab2, obs2, dr2, monitor7, local8):
        module.install(app, store)
    return app
