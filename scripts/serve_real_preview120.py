"""Serve a stable Studio checkout in the isolated BUILD-120 preview."""

import argparse
import os
import subprocess
from pathlib import Path

import uvicorn
from sqlalchemy.engine import make_url

from geo.infrastructure.db.session import create_db_engine
from geo.studio import api, service

PREVIEW_DATABASES = {8791: "geo_preview_real120", 8792: "geo_preview_real136"}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("checkout", type=Path)
    cli.add_argument("storage", type=Path)
    cli.add_argument("--port", type=int, choices=PREVIEW_DATABASES, default=8791)
    args = cli.parse_args()

    url = make_url(os.environ["GEO_DATABASE_URL"])
    if url.host != "127.0.0.1" or url.database != PREVIEW_DATABASES[args.port]:
        raise ValueError("preview requires its assigned loopback database")
    source = args.checkout.resolve(strict=True)
    import_root = source / "src"
    if not Path(api.__file__).resolve().is_relative_to(import_root):
        raise ValueError("set PYTHONPATH to the stable checkout src before launch")
    version = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    root = args.storage.resolve()
    original_storage = Path(os.environ["LOCALAPPDATA"]) / "UniversalGEO" / "Studio"
    if root.is_relative_to(original_storage.resolve()):
        raise ValueError("preview storage must be outside existing Studio")
    root.mkdir(parents=True, exist_ok=True)
    api.ROOT = service.ROOT = root
    engine = create_db_engine(url)
    try:
        application = api.studio(engine, workers=2)

        @application.get("/api/preview-version")
        def preview_identity():
            return {"source_commit": version, "database": url.database, "preview": True}

        uvicorn.run(application, host="127.0.0.1", port=args.port, access_log=False)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
