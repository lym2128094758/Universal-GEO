"""Control plane checks without reading weights or opening a model port."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from geo.studio import local8, models8
from scripts.models14_eval import run


def test_offline_faults_leave_no_stale_cache_or_subprocess():
    result = run()
    assert result["external_calls"] == result["model_loads"] == 0
    assert result["passed"] == result["total"] == 8, result["checks"]


def test_cancellation_requires_owner_and_backend_is_not_substituted(monkeypatch):
    class Store:
        def read(self, owner, kind, key):
            assert (owner, kind) == ("_", "project")
            return key in {"one", "two"}

    ready = Event()

    def hold(task, texts, *, backend, space, cancel, **_):
        assert (task, texts, backend, space) == (
            "nli",
            ["测试前提"],
            "dedicated",
            "one",
        )
        ready.set()
        if not cancel.wait(5):
            raise TimeoutError()
        raise InterruptedError()

    monkeypatch.setattr(models8.service, "infer", hold)
    app = FastAPI()
    local8.install(app, Store())
    url = "/api/models8"
    args = {
        "request": str(uuid4()),
        "space": "one",
        "action": "infer",
        "task": "nli",
        "texts": ["测试前提"],
        "query": "测试结论",
        "backend": "dedicated",
    }
    with TestClient(app) as client, ThreadPoolExecutor(1) as pool:
        task = pool.submit(client.post, url, json=args)
        assert ready.wait(3)
        assert client.post(url, json=args).status_code == 409
        assert client.post(url, json={**args, "action": "unload"}).status_code == 409
        stop = {**args, "action": "cancel"}
        assert client.post(url, json={**stop, "space": "two"}).status_code == 404
        assert client.post(url, json=stop).json()["status"] == "CANCELLING"
        assert task.result(timeout=3).json() == {
            "status": "CANCELLED",
            "production": False,
        }
        assert client.post(url, json=stop).status_code == 404
