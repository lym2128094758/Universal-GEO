import json
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from platform import python_version

import yaml


def test_module_entrypoint() -> None:
    output = subprocess.check_output([sys.executable, "-m", "geo"], text=True)
    assert sys.version_info[:2] == (3, 12)
    assert json.loads(output) == {
        "project": "universal-geo",
        "version": version("universal-geo"),
        "python": python_version(),
    }


def test_postgres_config() -> None:
    root = Path(__file__).resolve().parents[1]
    compose = yaml.safe_load((root / "docker-compose.yml").read_text(encoding="utf-8"))
    db = compose["services"]["db"]
    assert db["image"] == "pgvector/pgvector:pg18"
    assert db["mem_limit"] == "2g"
    assert db["environment"]["POSTGRES_PASSWORD"].startswith("${POSTGRES_PASSWORD:?")
    script = root / db["volumes"][1].split(":")[0]
    sql = script.read_text(encoding="utf-8")
    for extension in ("vector", "btree_gist"):
        assert f"CREATE EXTENSION IF NOT EXISTS {extension};" in sql
