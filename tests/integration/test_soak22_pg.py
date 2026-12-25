"""Set GEO_SOAK_SECONDS and GEO_SOAK_OUTPUT for the longer isolated acceptance run."""

import os
from pathlib import Path

from alembic import command
from alembic.config import Config

from scripts.soak22 import exercise


def test_worker_bursts(db):
    command.upgrade(Config("alembic.ini"), "head")
    duration = float(os.environ.get("GEO_SOAK_SECONDS", "2"))
    out = os.environ.get("GEO_SOAK_OUTPUT")
    result = exercise(db, duration, Path(out) if out else None)
    assert result["completed"] == result["sent"] > 0
    assert not result["retried"] and not result["failed"] and not result["pending"]
    assert len(result["disconnect_injection_s"]) == (2 if duration >= 30 else 1)
    assert result["stopped"] and result["pool_remaining"] == 0
