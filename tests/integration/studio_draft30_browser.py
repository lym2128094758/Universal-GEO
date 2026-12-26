"""Explicit Chromium acceptance with an isolated PostgreSQL DB. Invoke by path."""

import os
import socket
import subprocess
import threading
import time
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config

from geo.studio import api
from geo.studio.store import Store


@contextmanager
def isolated_studio(db, tmp_path, monkeypatch):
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
            yield origin
        finally:
            server.should_exit = True
            worker.join(8)
        assert not worker.is_alive()


def test_first_version_after_browser_restart(db, tmp_path, monkeypatch):
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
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
            raw = "# 自习室预约\r\n\r\n前往借阅台登记。临时变更请提前取消。".encode()
            key = sha256(raw).hexdigest()
            assert rows[0]["body"]["origin"]["sha256"] == key
            assert (
                tmp_path / "objects" / sha256("研究草稿".encode()).hexdigest() / key
            ).read_bytes() == raw
            drafts = store.read("研究草稿", "draft")
            assert len(drafts) == 2 and all(
                r["body"]["origin"]["sha256"] == key for r in drafts
            )


def test_adjacent_and_cumulative_in_real_browser(db, tmp_path, monkeypatch):
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        store = Store(db)
        name = "逐轮对照"
        space = "研究草稿"
        store.save(
            space,
            "article",
            name,
            {
                "name": name,
                "format": "markdown",
                "frozen": [],
                "text": Path("configs/studio_flow_sample.md")
                .read_text(encoding="utf8")
                .strip(),
                "query": "自习室预约",
                "queries": ["自习室预约", "资料阅览", "热带雨林植物"],
            },
        )
        subprocess.run(
            [
                os.environ["GEO_BROWSER_NODE"],
                "scripts/studio_steps37.cjs",
                origin,
                os.environ["GEO_BROWSER_EVIDENCE"],
            ],
            timeout=70,
            check=True,
        )
        rows = store.read(space, "flow_run")
        assert len(rows) == 1
        run = rows[0]["body"]
        assert run["counts"]["model_calls"] == 0 and not run["publication"]
        assert len(run["rounds"]) >= 2
        assert len(store.read(space, "article", name, history=True)) == 1
        (review,) = store.read(space, "flow_feedback", run["execution_id"], history=True)
        assert review["body"]["action"] == "reject"
        assert (
            store.read(space, "draft", name)[0]["body"]["queries"][-1]
            == "另一窗口追加问题"
        )
        for i, r in enumerate(run["rounds"]):
            v = r["step_change"]
            assert v["reference"] == ("PREVIOUS_ACCEPTABLE" if i else "ORIGINAL")
            assert v["paired"]["query"] == 2 and v["total_queries"] == 3
            assert v["by_query"][2]["query_gain"] is None
            assert v["actual_cost"] is None and v["business"] is None


def test_first_version_fences_newer_draft_in_second_window(db, tmp_path, monkeypatch):
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        store = Store(db)
        space = "研究草稿"
        names = ["新稿并发keepDraft", "新稿并发save"]
        for name in names:
            store.save(
                space,
                "draft",
                name,
                {
                    "revision": 0,
                    "format": "text",
                    "query": "预约",
                    "text": "第一窗口起点",
                    "frozen": [],
                },
            )
        subprocess.run(
            [
                os.environ["GEO_BROWSER_NODE"],
                "scripts/studio_concurrent39.cjs",
                origin,
                os.environ["GEO_BROWSER_EVIDENCE"],
            ],
            timeout=75,
            check=True,
        )
        for name in names:
            assert not store.read(space, "article", name)
            drafts = store.read(space, "draft", name, history=True)
            assert len(drafts) == 2
            assert drafts[0]["body"]["text"] == "第二窗口更新"


def test_conflict_copy_in_two_windows(db, tmp_path, monkeypatch):
    from geo.studio.article import read_document
    from geo.studio.objects27 import persist

    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        store = Store(db)
        space = "研究草稿"
        raw = "图书馆预约，凭借阅证登记。".encode()
        source = read_document(raw, "text")
        persist(tmp_path, space, raw, source["origin"]["sha256"])
        names = ["冲突转存keepDraft", "冲突转存save"]
        for name in [*names, "已占用的名称"]:
            body = {
                **source,
                "revision": 0,
                "query": "预约",
                "queries": ["预约", "如何取消"],
                "frozen": [[0, 3]] if name == names[0] else [],
            }
            store.save(space, "draft", name, body)
        subprocess.run(
            [
                os.environ["GEO_BROWSER_NODE"],
                "scripts/studio_conflict40.cjs",
                origin,
                os.environ["GEO_BROWSER_EVIDENCE"],
            ],
            timeout=75,
            check=True,
        )
        assert not store.read(space, "article")
        assert len(store.read(space, "draft", "已占用的名称", history=True)) == 1
        for name in names:
            rows = store.read(space, "draft", name, history=True)
            assert len(rows) == 2 and rows[0]["body"]["query"] == "第二窗口查询"
            (copy,) = store.read(space, "draft", name + " · 本地副本", history=True)
            saved = copy["body"]
            assert saved["text"] == (
                raw.decode() if name == names[0] else "本地追加的独立正文"
            )
            assert saved["queries"] == ["第一窗口查询", "如何取消"]
            assert saved["frozen"] == ([[0, 3]] if name == names[0] else [])
            assert saved["origin"] == source["origin"]
            assert saved["revision"] == 0


def test_existing_article_preserves_unreviewed_drafts(db, tmp_path, monkeypatch):
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        store = Store(db)
        space = "研究草稿"
        for name in ("已有草稿", "另一窗口更新"):
            body = {
                "name": name,
                "format": "text",
                "query": "预约",
                "text": "已有正式文章",
                "frozen": [],
            }
            store.save(space, "article", name, body)
            if name == "已有草稿":
                store.save(
                    space, "draft", name, {**body, "text": "待恢复草稿", "revision": 1}
                )
        subprocess.run(
            [
                os.environ["GEO_BROWSER_NODE"],
                "scripts/studio_existing42.cjs",
                origin,
                os.environ["GEO_BROWSER_EVIDENCE"],
            ],
            timeout=65,
            check=True,
        )
        drafts = store.read(space, "draft", "已有草稿", history=True)
        assert [x["body"]["text"] for x in drafts] == [
            "已恢复并编辑",
            "待恢复草稿",
            "待恢复草稿",
        ]
        assert len(store.read(space, "article", "另一窗口更新", history=True)) == 1
        assert (
            store.read(space, "draft", "另一窗口更新")[0]["body"]["text"]
            == "另一窗口新稿"
        )
