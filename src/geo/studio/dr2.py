"""Single-machine PostgreSQL logical recovery. Restore only to a newly generated database."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

from geo.studio.service import ROOT

BASE = Path(__file__).resolve().parents[3]
LOCK = threading.Lock()
OWNER = "geo_studio"
ID = re.compile("[0-9a-f]{32}")
DB = "geo_offline"
ADMIN = "postgres"


def require(cond, message):
    if not cond:
        raise ValueError(message)


def connect(name):
    require(
        name in (DB, ADMIN) or re.fullmatch("geo_dr_[0-9a-f]{32}", name),
        "非法数据库名称",
    )
    return psycopg.connect(
        host="127.0.0.1",
        port=55631,
        user=OWNER,
        dbname=name,
        options="-c timezone=UTC -c DateStyle=ISO -c extra_float_digits=3 -c statement_timeout=90000",
        autocommit=True,
        connect_timeout=4,
    )


def fingerprint(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def safe(path):
    require(
        not path.is_symlink() and not path.is_junction(), "不遍历符号链接或目录联接"
    )
    return path


def under(root, name):
    require(
        isinstance(name, str) and "\\" not in name and ":" not in name and name,
        "归档路径无效",
    )
    candidate = Path(name)
    require(
        not candidate.is_absolute() and ".." not in candidate.parts and candidate.parts,
        "拒绝越界路径",
    )
    path = safe(root)
    for part in candidate.parts:
        path = safe(path / part)
    require(path.resolve().is_relative_to(root.resolve()), "拒绝越界路径")
    return path


def files(root):
    known = {}
    for key in ("objects", "runs"):
        folder = safe(root / key)
        if not folder.exists():
            continue
        for path in folder.rglob("*"):
            if safe(path).is_file():
                known[path.relative_to(root).as_posix()] = path
    for path in (BASE / "configs").glob("studio_lab*.json"):
        known["configs/" + path.name] = safe(path)
    return known


def schema(db):
    require(
        db.execute("select count(*) from pg_largeobject_metadata").fetchone()[0] == 0,
        "数据库包含额外大对象，不能用本格式完整备份",
    )
    columns = db.execute("""SELECT n.nspname,c.relname,a.attname,a.attgenerated::text,
        format_type(a.atttypid,a.atttypmod), a.attnotnull, a.attidentity::text,
        array_position(i.indkey::int2[],a.attnum)
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
        LEFT JOIN pg_index i ON i.indrelid=c.oid AND i.indisprimary
        WHERE c.relkind IN ('r','p') AND NOT c.relispartition
        AND n.nspname NOT LIKE 'pg_%' AND n.nspname<>'information_schema'
        ORDER BY n.nspname,c.relname,a.attnum""").fetchall()
    tables = {}
    for ns, rel, col, gen, kind, required, ident, key in columns:
        require(
            ns in ("geo_core", "geo_studio", "public")
            and re.fullmatch("[a-z][a-z0-9_]*", rel),
            "发现未受控关系",
        )
        item = tables.setdefault(
            ns + "." + rel,
            {"schema": ns, "name": rel, "cols": [], "keys": {}, "layout": []},
        )
        if not gen:
            item["cols"].append(col)
        if key is not None:
            item["keys"][key] = col
        item["layout"].append([col, kind, required, gen, ident])
    for item in tables.values():
        item["keys"] = [v for k, v in sorted(item["keys"].items())]
        require(item["keys"] and item["cols"], "缺少确定性的主键顺序")
    return tables


def metadata(db):
    return {
        "tables": schema(db),
        "extensions": dict(
            db.execute("SELECT extname,extversion FROM pg_extension").fetchall()
        ),
        "version": db.execute("SELECT version_num FROM alembic_version").fetchone()[0],
        "server": db.execute("SHOW server_version_num").fetchone()[0],
    }


def sequences(db):
    items = {}
    for ns, tab in db.execute("SELECT schemaname,sequencename FROM pg_sequences"):
        require(ns in ("geo_core", "geo_studio", "public"), "序列不属于目标工程")
        items[ns + "." + tab] = list(
            db.execute(
                sql.SQL("SELECT last_value,is_called FROM {}").format(
                    sql.Identifier(ns, tab)
                )
            ).fetchone()
        )
    return items


def names(cols):
    return sql.SQL(",").join(map(sql.Identifier, cols))


def relation(t):
    return sql.Identifier(t["schema"], t["name"])


def extract(db, t, path=None):
    stmt = sql.SQL(
        "COPY (SELECT {} FROM {} ORDER BY {}) TO STDOUT (FORMAT text, ENCODING 'UTF8')"
    ).format(names(t["cols"]), relation(t), names(t["keys"]))
    digest = hashlib.sha256()
    n = 0
    with db.cursor() as cur, cur.copy(stmt) as cp:
        while block := cp.read():
            digest.update(block)
            n += bytes(block).count(b"\n")
            if path:
                path.write(block)
    return {"rows": n, "sha256": digest.hexdigest()}


def snapshot(db, directory):
    meta = metadata(db)
    require(
        db.execute(
            "SELECT count(*) FROM geo_studio.jobs WHERE status='running'"
        ).fetchone()[0]
        == 0,
        "后台任务正在运行，请等待当前任务完成再备份",
    )
    seq = sequences(db)
    data = {}
    path = directory / "database"
    path.mkdir()
    for key, table in meta["tables"].items():
        with (path / (key + ".copy")).open("xb") as out:
            data[key] = extract(db, table, out)
    return {"metadata": meta, "data": data, "sequences": seq}


def compare(db, manifest):
    require(metadata(db) == manifest["metadata"], "恢复库的结构或扩展与快照不符")
    for key, t in manifest["metadata"]["tables"].items():
        require(extract(db, t) == manifest["data"][key], "逐表哈希不符 " + key)
    require(sequences(db) == manifest["sequences"], "序列不一致")
    counts = {}
    for label, statement in {
        "article_versions": "SELECT count(*) FROM geo_studio.records WHERE kind='article'",
        "jobs": "SELECT count(*) FROM geo_studio.jobs",
        "experiments": "SELECT count(*) FROM geo_studio.jobs WHERE kind IN ('experiment','lab2_experiment') AND status='done'",
        "events": "SELECT count(*) FROM geo_studio.events",
        "config_records": "SELECT count(*) FROM geo_studio.records WHERE kind IN ('settings','project')",
        "checkpoints": "SELECT count(*) FROM geo_studio.jobs WHERE checkpoint IS NOT NULL",
        "pending": "SELECT count(*) FROM geo_studio.jobs WHERE status IN ('queued','paused')",
    }.items():
        counts[label] = db.execute(statement).fetchone()[0]
    return counts


def inspect_manifest(folder):
    file = safe(folder / "manifest.json")
    require(
        file.is_file()
        and fingerprint(file)
        == safe(folder / "manifest.sha256").read_text("ascii").strip(),
        "备份清单损坏",
    )
    payload = json.loads(file.read_bytes())
    require(payload["id"] == folder.name and payload["database"] == DB, "快照来源不符")
    return payload


def summary(m):
    return {
        "id": m["id"],
        "created": m["created"],
        "version": m["metadata"]["version"],
        "tables": len(m["data"]),
        "rows": sum(t["rows"] for t in m["data"].values()),
        "sequences": len(m["sequences"]),
        **{
            k: sum(path.startswith(k + "/") for path in m["files"])
            for k in ("objects", "runs", "configs")
        },
    }


def backup(root=ROOT):
    key = uuid4().hex
    folder = under(root, "recovery/backup/" + key)
    folder.mkdir(parents=True)
    with closing(connect(DB)) as db, db.transaction():
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        m = snapshot(db, folder)
        paths = files(root)
        checks = {}
        for name, source in paths.items():
            target = under(folder, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            checks[name] = fingerprint(target)
            if name.startswith("objects/"):
                require(target.name == checks[name], "对象摘要不符")
        require(
            checks == {k: fingerprint(p) for k, p in files(root).items()},
            "快照期间出现文件变更",
        )
        require(m["sequences"] == sequences(db), "备份期间队列状态发生变化，请重试")
    m.update(id=key, created=datetime.now(UTC).isoformat(), files=checks, database=DB)
    index = folder / "manifest.json"
    index.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "manifest.sha256").write_text(fingerprint(index), encoding="ascii")
    return summary(m)


def hydrate(db, folder, m):
    name = db.execute("SELECT current_database()").fetchone()[0]
    require(re.fullmatch("geo_dr_[0-9a-f]{32}", name), "仅允许恢复至新建验证库")
    require(
        metadata(db) == m["metadata"] and sequences(db).keys() == m["sequences"].keys(),
        "结构不匹配",
    )
    tables = schema(db)
    require(set(tables) == set(m["data"]), "数据表集合不一致")
    with db.transaction():
        db.execute("SET LOCAL session_replication_role='replica'")
        targets = sql.SQL(",").join(relation(t) for t in tables.values())
        db.execute(sql.SQL("TRUNCATE TABLE {}").format(targets))
        for key, table in tables.items():
            path = under(folder, "database/" + key + ".copy")
            require(fingerprint(path) == m["data"][key]["sha256"], "表快照损坏")
            stmt = sql.SQL(
                "COPY {} ({}) FROM STDIN (FORMAT text, ENCODING 'UTF8')"
            ).format(relation(table), names(table["cols"]))
            with path.open("rb") as fp, db.cursor() as cur, cur.copy(stmt) as cp:
                while block := fp.read(1048576):
                    cp.write(block)
        for key, (value, called) in m["sequences"].items():
            db.execute("SELECT setval(%s::regclass,%s,%s)", (key, value, called))
    return compare(db, m)


def restore(key, root=ROOT):
    require(isinstance(key, str) and ID.fullmatch(key), "请选择有效的备份编号")
    folder = under(root, "recovery/backup/" + key)
    m = inspect_manifest(folder)
    revision = m["metadata"]["version"]
    require(re.fullmatch("[a-zA-Z0-9_]+", revision), "迁移版本无效")
    token = uuid4().hex
    restored = under(root, "recovery/restored/" + token)
    restored.mkdir(parents=True)
    for filename, digest in m["files"].items():
        require(filename.startswith(("objects/", "runs/", "configs/")), "非法快照成员")
        source = under(folder, filename)
        destination = under(restored, filename)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        require(fingerprint(destination) == digest, "文件还原校验失败")
    name = "geo_dr_" + token
    with closing(connect(ADMIN)) as admin:
        admin.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                sql.Identifier(name)
            )
        )
        try:
            env = os.environ.copy()
            env["GEO_DATABASE_URL"] = (
                f"postgresql+psycopg://{OWNER}@127.0.0.1:55631/{name}"
            )
            proc = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", revision],
                check=False,
                cwd=BASE,
                env=env,
                capture_output=True,
                timeout=120,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            require(proc.returncode == 0, "验证库初始化失败，请检查迁移与本机依赖")
            with closing(connect(name)) as db:
                counts = hydrate(db, folder, m)
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))
    result = (
        summary(m)
        | counts
        | {
            "restored": token,
            "verified": "MATCH",
            "temporary_database_removed": True,
            "source_database_modified": False,
            "workers_started": False,
        }
    )
    (restored / "verification.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    return result


def install(app, store):
    def local():
        endpoint = make_url(store.engine.url)
        if (endpoint.host, endpoint.port, endpoint.database, endpoint.username) != (
            "127.0.0.1",
            55631,
            DB,
            OWNER,
        ):
            raise PermissionError()

    @app.get("/api/dr2")
    def status():
        local()
        results = []
        for p in under(ROOT, "recovery/backup").glob("*/manifest.sha256"):
            if ID.fullmatch(p.parent.name):
                try:
                    results.append(summary(inspect_manifest(safe(p.parent))))
                except (OSError, KeyError, ValueError):
                    results.append(
                        {"id": p.parent.name, "created": "", "error": "备份清单损坏"}
                    )
        from geo.studio.objects27 import staging_status

        return {
            "import_staging": staging_status(ROOT),
            "copies": sorted(results, key=lambda row: row["created"], reverse=True),
            "free_mib": shutil.disk_usage(ROOT).free // 1048576,
        }

    @app.post("/api/dr2")
    def perform(p: dict):
        local()
        if p.get("confirm") is not True:
            raise PermissionError()
        if not LOCK.acquire(blocking=False):
            raise ValueError("另一备份或恢复任务正在运行")
        try:
            if p["action"] == "backup":
                return backup()
            if p["action"] == "restore":
                return restore(p["id"])
            raise ValueError("未知操作")
        except (OSError, psycopg.Error, subprocess.TimeoutExpired) as exc:
            raise ValueError("恢复任务未完成，请检查数据库状态及可用磁盘空间") from exc
        finally:
            LOCK.release()
