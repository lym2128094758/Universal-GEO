"""Local CLI. Never initializes an external provider or a production DB."""

import argparse
import json
import logging
import os
import threading
from logging.config import dictConfig
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config

from geo.infrastructure.db.session import create_db_engine, database_url
from geo.studio.api import studio
from geo.studio.service import DEMO, ROOT, generate, overview, seed, snapshot_store
from geo.studio.store import Store


class SafeFormatter(logging.Formatter):
    def format(self, record):
        if record.exc_info:
            event = record.exc_info[0].__name__
        elif record.msg in (
            "Application startup complete.",
            "Application shutdown complete.",
            "Shutting down",
            "Waiting for application startup.",
            "Waiting for application shutdown.",
        ):
            event = record.msg
        else:
            event = "server-event"
        return f"{self.formatTime(record)} {record.levelname} {event}"


def configure_logs(root):
    """Keep lifecycle notices and exception types, never exception payloads or URLs."""
    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {"safe": {"()": SafeFormatter}},
            "handlers": {
                "studio": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "filename": str(root / "service-runtime.log"),
                    "encoding": "utf-8",
                    "maxBytes": 2_000_000,
                    "backupCount": 4,
                    "formatter": "safe",
                }
            },
            "loggers": {
                "uvicorn": {
                    "handlers": ["studio"],
                    "level": "INFO",
                    "propagate": False,
                },
                "uvicorn.error": {"handlers": [], "level": "INFO", "propagate": True},
                "uvicorn.access": {"handlers": [], "propagate": False},
            },
        }
    )


def serve(engine):
    ROOT.mkdir(parents=True, exist_ok=True)
    configure_logs(ROOT)
    app = studio(engine)
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=8763,
            access_log=False,
            proxy_headers=False,
            log_config=None,
        )
    )
    sentinel = ROOT / f"stop-{os.getpid()}"

    def poll():
        while not server.should_exit:
            if sentinel.exists():
                sentinel.unlink()
                server.should_exit = True
                return
            threading.Event().wait(0.35)

    threading.Thread(target=poll, daemon=True).start()
    server.run()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "action",
        choices=[
            "doctor",
            "migrate",
            "seed",
            "serve",
            "backup",
            "history",
            "demo",
            "export",
            "experiment",
        ],
    )
    ap.add_argument("--space", default="离线示例")
    ap.add_argument("--config", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    url = database_url()
    if (url.host, url.database, url.port) != ("127.0.0.1", "geo_offline", 55631):
        raise ValueError("Use the isolated Studio database")
    engine = create_db_engine(url)
    store = Store(engine)
    if args.action == "serve":
        return serve(engine)
    if args.action == "migrate":
        command.upgrade(Config("alembic.ini"), "head")
    elif args.action == "seed":
        seed(store)
    elif args.action == "experiment":
        from geo.build_lab import run_experiment

        if not args.config or not args.out:
            ap.error("pass --config and --out")
        print(run_experiment(json.loads(args.config.read_bytes()), args.out)["status"])
    else:
        if args.action == "history":
            report = overview()
            data = {
                k: v
                for k, v in report.items()
                if k in ("available", "ledger", "audit", "reward")
            }
        elif args.action == "demo":
            from geo.build_verify import verify

            candidate = generate({**DEMO, "algorithm": "ROLLING_H2"})
            data = {
                "source": "SYNTHETIC",
                "preview": candidate,
                "verification": verify(DEMO["text"], candidate["text"]),
            }
        elif args.action == "backup":
            data = snapshot_store(store, args.space)
        elif args.action == "export":
            from geo.build_lab import default_config

            data = default_config()
        else:
            import shutil
            from importlib.metadata import version

            data = {
                "database": store.rows("select version_num from alembic_version"),
                "pgvector": store.rows(
                    "select extversion from pg_extension where extname='vector'"
                ),
                "packages": {
                    k: version(k)
                    for k in ("uvicorn", "psycopg", "duckdb", "ortools", "numpy")
                },
                "pdftotext": bool(shutil.which("pdftotext")),
                "external": False,
            }
        result = json.dumps(data, ensure_ascii=False, default=str, indent=2)
        if args.out:
            args.out.write_text(result, encoding="utf8")
        else:
            print(result)


if __name__ == "__main__":
    main()
