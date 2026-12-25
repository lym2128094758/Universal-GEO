"""Explicit Chromium acceptance with an isolated PostgreSQL DB. Invoke by path."""

import os
import socket
import subprocess
import threading
import time
from hashlib import sha256

import uvicorn
from alembic import command
from alembic.config import Config

from geo.studio import api
from geo.studio.store import Store


def test_first_version_after_browser_restart(db, tmp_path, monkeypatch):
    monkeypatch.setattr(api, "ROOT", tmp_path)
    command.upgrade(Config("alembic.ini"), "head")
    config = uvicorn.Config(
        api.studio(db, workers=0), host="127.0.0.1", log_level="error"
    )
    server = uvicorn.Server(config)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{sock.getsockname()[1]}"
        worker = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        worker.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(0.025)
            assert server.started
            subprocess.run(
                [
                    os.environ["GEO_BROWSER_NODE"],
                    "scripts/studio_draft30.cjs",
                    origin,
                    os.environ["GEO_BROWSER_EVIDENCE"],
                ],
                timeout=75,
                check=True,
            )
            store = Store(db)
            name = "新稿恢复演练" + (
                ".md" if os.getenv("GEO_BROWSER_IMPORT") == "1" else ""
            )
            rows = store.read("研究草稿", "article", name, history=True)
            assert len(rows) == 1 and rows[0]["revision"] == 1
            assert rows[0]["body"]["queries"] == ["如何预约", "怎样取消"]
            assert rows[0]["body"]["text"].endswith("临时变更请提前取消。")
            assert store.read("研究草稿", "draft", name)
            assert not store.read("离线示例", "draft", name)
            if name.endswith(".md"):
                raw = (
                    "# 自习室预约\r\n\r\n前往借阅台登记。临时变更请提前取消。".encode()
                )
                key = sha256(raw).hexdigest()
                assert rows[0]["body"]["origin"]["sha256"] == key
                assert (
                    tmp_path / "objects" / sha256("研究草稿".encode()).hexdigest() / key
                ).read_bytes() == raw
                drafts = store.read("研究草稿", "draft")
                assert len(drafts) == 2 and all(
                    r["body"]["origin"]["sha256"] == key for r in drafts
                )
        finally:
            server.should_exit = True
            worker.join(8)
        assert not worker.is_alive()
