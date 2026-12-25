"""Bounded local fault injection for BUILD-014. No models loaded and no HTTP traffic."""

import argparse
import base64
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

from geo.studio import models8 as m


def _outcome(call):
    try:
        call()
    except (
        ValueError,
        TimeoutError,
        InterruptedError,
        OSError,
        AttributeError,
    ) as error:
        return type(error).__name__
    return "ACCEPTED"


def run():
    checks = []

    def add(name, expected, actual, **details):
        checks.append(
            {
                "case": name,
                "expected": expected,
                "actual": actual,
                "pass": expected == actual,
                **details,
            }
        )

    service = m.LocalService()
    cancel = threading.Event()

    def late(*_):
        cancel.set()
        return [[1.0, 0.0]]

    with patch.object(service, "_run_dense", late):
        exc = _outcome(
            lambda: service.infer("embedding", ["synthetic"], space="A", cancel=cancel)
        )
        add(
            "cancel_before_cache_commit",
            ["InterruptedError", 0],
            [exc, len(service.cache)],
        )
    service.unload()
    with patch.object(service, "_run_dense", lambda *_: [[1.0, 0.0]]):
        cold = service.infer("embedding", ["a"], space="A")
        hot = service.infer("embedding", ["a"], space="A")
        other = service.infer("embedding", ["a"], space="B")
        add(
            "project_cache_partition",
            [1, 0, 1],
            [r["info"]["computed"] for r in (cold, hot, other)],
        )
    service.unload()
    with service.lock:
        start = time.perf_counter()
        result = _outcome(
            lambda: service.infer("embedding", ["a"], space="test", timeout=0.01)
        )
        ms = round((time.perf_counter() - start) * 1000, 2)
        add("busy_wait_10ms", ["TimeoutError", True], [result, ms <= 60], elapsed_ms=ms)
    with tempfile.TemporaryDirectory(prefix="geo14-") as folder:
        p = Path(folder) / "standin"
        p.write_bytes(b"")
        add(
            "empty_artifact",
            "ValueError",
            _outcome(
                lambda: m._verify(
                    p, hashlib.sha256(b"").hexdigest(), time.monotonic() + 1, None
                )
            ),
        )
        p.write_bytes(b"unchanged")
        old = hashlib.sha256(p.read_bytes()).hexdigest()
        p.write_bytes(b"changed")
        add(
            "wrong_digest",
            "ValueError",
            _outcome(lambda: m._verify(p, old, time.monotonic() + 1, None)),
        )
    with patch.object(
        m, "_language_batch", return_value=([{"value": "x", "usage": {}}], {})
    ):
        add(
            "duplicate_classes",
            "ValueError",
            _outcome(
                lambda: service.infer(
                    "classification", ["a"], space="test", query="x|x"
                )
            ),
        )
    add(
        "null_model_output",
        "ValueError",
        _outcome(lambda: m._parse("llm", None, "", "")),
    )
    # Make a child that never drains stdin until it exits. Windows communicate()
    # can block on that write even with a timeout. The child has a hard 1s cap.
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        + struct.pack(">II", 64, 32)
        + b"\0" * 500_000
    )
    image = base64.b64encode(png).decode()
    children = []
    launch = subprocess.Popen

    def tracked(*args, **kwargs):
        child = launch(*args, **kwargs)
        children.append(child)
        return child

    with (
        patch.object(m, "_languages", lambda *args, **kw: ["en-US"]),
        patch.object(
            m, "_ps", lambda _: [sys.executable, "-c", "import time;time.sleep(1)"]
        ),
        patch.object(m.subprocess, "Popen", tracked),
    ):
        start = time.perf_counter()
        outcome = _outcome(
            lambda: m._ocr(image, "en-US", time.monotonic() + 0.12, None)
        )
        ms = round((time.perf_counter() - start) * 1000, 2)
        add(
            "blocked_stdin_timeout",
            ["TimeoutError", True, True],
            [
                outcome,
                ms < 600,
                bool(children) and all(p.poll() is not None for p in children),
            ],
            elapsed_ms=ms,
        )
    return {
        "type": "LOCAL_FAULT_INJECTION",
        "backend": "TEST_DOUBLES_AND_SLEEPING_SUBPROCESS",
        "model_loads": 0,
        "external_calls": 0,
        "checks": checks,
        "passed": sum(c["pass"] for c in checks),
        "total": len(checks),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output
    report = run()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False))
    raise SystemExit(int(report["passed"] != report["total"]))
