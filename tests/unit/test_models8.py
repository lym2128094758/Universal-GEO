"""Boundaries and concurrency tests, independent of the host's model cache."""

import base64
import hashlib
import struct
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from geo.studio import models8 as m


def test_local_hash_rejects_corruption_and_stops_before_loading(tmp_path):
    p = tmp_path / "fixture"
    p.write_bytes(b"unchanged")
    h = hashlib.sha256(p.read_bytes()).hexdigest()
    assert m._verify(p, h, time.monotonic() + 1, None) == h
    p.write_bytes(b"changed")
    with pytest.raises(ValueError, match="完整性"):
        m._verify(p, h, time.monotonic() + 1, None)
    with pytest.raises(TimeoutError):
        m._verify(p, h, 0, None)
    with pytest.raises(ValueError, match="缺失"):
        m._verify(tmp_path / "absent", h, time.monotonic() + 1, None)


def test_cache_project_isolation_coalescing_and_copy_on_read(monkeypatch):
    s = m.LocalService(cache_size=2)
    batches = []

    def compute(texts, *_):
        batches.append(texts)
        return [[1.0, 0.0] if t == "a" else [0.0, 1.0] for t in texts]

    monkeypatch.setattr(s, "_run_dense", compute)
    result = s.infer("embedding", ["a", "a", "b"], space="research")
    result["output"][0][0] = 2
    assert s.infer("embedding", ["a"], space="research")["output"] == [[1, 0]]
    s.infer("embedding", ["a"], space="other")
    assert batches == [["a", "b"], ["a"]]
    assert len(s.cache) == 2
    assert s.unload() == {"loaded": False, "entries": 0}
    assert not s.cache


def test_service_serializes_concurrent_misses_and_cancels_waiters(monkeypatch):
    s = m.LocalService()
    enter, release, cancel = threading.Event(), threading.Event(), threading.Event()

    def compute(*_):
        enter.set()
        assert release.wait(timeout=3)
        return [[1.0, 0.0]]

    monkeypatch.setattr(s, "_run_dense", compute)
    with ThreadPoolExecutor(max_workers=2) as pool:
        f = pool.submit(s.infer, "embedding", ["a"], space="x")
        assert enter.wait(timeout=1)
        waiter = pool.submit(s.infer, "embedding", ["b"], space="x", cancel=cancel)
        cancel.set()
        with pytest.raises(InterruptedError):
            waiter.result(timeout=1)
        with pytest.raises(TimeoutError):
            s.infer("embedding", ["a"], space="x", timeout=0.01)
        release.set()
        assert f.result()["status"] == "COMPLETED"


def test_similarity_rerank_and_dedup_are_different_outputs():
    vecs = [[1.0, 0.0], [0.0, 1.0], [1.0, 0.0]]
    assert [r["index"] for r in m._dense_output("similarity", vecs, 0.95)] == [0, 1]
    assert [r["index"] for r in m._dense_output("reranker", vecs, 0.95)] == [1, 0]
    assert m._dense_output("dedup", vecs, 0.95) == [
        {"left": 2, "right": 0, "score": 1.0}
    ]


def test_generation_constraints_reject_unanchored_values_and_invalid_labels():
    assert m._parse("ner", '["成都","成都"]', "", "去成都。") == ["成都"]
    with pytest.raises(ValueError, match="依据"):
        m._parse("ner", '["武汉"]', "", "去成都。")
    with pytest.raises(ValueError, match="三分类"):
        m._parse("nli", "I don't know", "", "")
    with pytest.raises(ValueError, match="类别"):
        m._parse("classification", "C", "A|B", "")
    assert m._parse("nli", "NEUTRAL", "", "") == "NEUTRAL"


def test_ocr_rejects_paths_and_unbounded_images():
    with pytest.raises(ValueError):
        m._png("C:/private.png")
    png_header = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        + struct.pack(">II", 4096, 4096)
        + b"\0" * 12
    )
    with pytest.raises(ValueError, match="尺寸"):
        m._png(base64.b64encode(png_header).decode())


def test_no_unavailable_gpu_or_remote_fallback(monkeypatch):
    monkeypatch.setattr(m, "_gpus", lambda: [{"free_mib": 32}])
    monkeypatch.setattr(m, "_memory", lambda: {"available_mib": 7000})
    assert m._device() == "CPU"
    monkeypatch.setattr(m, "_memory", lambda: {"available_mib": 1024})
    with pytest.raises(ValueError, match="内存"):
        m._device()


def test_invalid_or_cancelled_request_never_starts_a_backend(monkeypatch):
    s = m.LocalService()
    monkeypatch.setattr(s, "_run_dense", lambda *_: pytest.fail("unexpected load"))
    monkeypatch.setattr(m, "_language_batch", lambda *_: pytest.fail("unexpected load"))
    for inp in [
        ("classification", ["a"], "OnlyOneClass"),
        ("similarity", ["x"], ""),
        ("embedding", [""] * 10, ""),
        ("llm", ["x" * 701], ""),
        ("external", ["a"], ""),
    ]:
        with pytest.raises(ValueError):
            s.infer(inp[0], inp[1], query=inp[2], space="local")
    c = threading.Event()
    c.set()
    with pytest.raises(InterruptedError):
        s.infer("llm", ["abc"], space="local", cancel=c)
    with pytest.raises(ValueError):
        s.infer("embedding", ["a"], space="")


def test_no_silent_substitution_for_missing_or_tampered_specialist(
    tmp_path, monkeypatch
):
    import json

    s = m.LocalService()
    monkeypatch.setattr(m, "_optional_dir", lambda task: tmp_path)
    monkeypatch.setattr(
        m, "_language_batch", lambda *_: pytest.fail("unexpected prompt fallback")
    )
    with pytest.raises(ValueError, match="未安装"):
        s.infer("nli", ["a"], query="b", space="x", backend="dedicated")
    pins = {}
    for name in ("model.onnx", "config.json", "tokenizer.json"):
        (tmp_path / name).write_bytes(name.encode())
        pins[name] = hashlib.sha256(name.encode()).hexdigest()
    (tmp_path / "pins.json").write_text(json.dumps(pins))
    assert m._optional_pins("nli", time.monotonic() + 1, None)[0] == tmp_path
    (tmp_path / "tokenizer.json").write_bytes(b"changed")
    with pytest.raises(ValueError, match="完整性"):
        s.infer("reranker", ["a"], query="b", space="x", backend="dedicated")
    with pytest.raises(ValueError, match="本机后端"):
        s.infer("llm", ["a"], space="x", backend="remote")


def test_weight_validation_preserves_cancellation(tmp_path):
    c = threading.Event()
    c.set()
    path = tmp_path / "mock"
    path.write_bytes(b"anything")
    with pytest.raises(InterruptedError):
        m._verify(path, "", time.monotonic() + 1, c)


def test_runtime_does_not_fan_out_environment_to_llama(monkeypatch):
    monkeypatch.setenv("UNRELATED_TEST_SETTING", "do-not-copy")
    with m._runtime(False) as (path, env):
        assert path.name == "llama-server.exe" and "UNRELATED_TEST_SETTING" not in env
        assert set(env) <= {"WINDIR", "SYSTEMROOT", "TMP", "TEMP", "PATH"}
