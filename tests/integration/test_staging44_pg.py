from types import SimpleNamespace

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import URL

from geo.studio import dr2
from geo.studio.api import studio


def test_recovery_lists_aggregate_staging_metadata_only(db, tmp_path, monkeypatch):
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(dr2, "ROOT", tmp_path)
    folder = tmp_path / "incoming"
    folder.mkdir()
    (folder / "article-abc.part").write_bytes(b"synthetic input")
    # A throwaway database is never the installed recovery endpoint.
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:
        assert client.get("/api/dr2").status_code == 403

    # Exercise the read-only status handler with endpoint metadata only.
    # No engine or connection to an installed database is constructed.
    endpoint = URL.create(
        "postgresql+psycopg",
        username=dr2.OWNER,
        host="127.0.0.1",
        port=55631,
        database=dr2.DB,
    )
    app = FastAPI()
    dr2.install(app, SimpleNamespace(engine=SimpleNamespace(url=endpoint)))
    with TestClient(app, base_url="http://localhost") as client:
        result = client.get("/api/dr2")
        assert result.status_code == 200
        info = result.json()["import_staging"]
        assert info["files"] == 1 and info["bytes"] == 15
        assert info["review_files"] == 0
        assert "article-abc" not in result.text and "synthetic input" not in result.text
        assert (folder / "article-abc.part").read_bytes() == b"synthetic input"
