"""Version-pinned, per-family research receipts. No provider calls in the runner."""

import hashlib
import json
import os
import shutil
import time
from collections import Counter
from pathlib import Path

from scripts.geo_research_runner import digest, store


def file_hash(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def code_hash(paths):
    return digest({str(p): file_hash(p) for p in paths})


def freeze(out, files):
    out.mkdir(exist_ok=True, parents=True)
    for key, value in files.items():
        data = (
            value
            if isinstance(value, str)
            else json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)
        )
        p = out / key
        if p.exists():
            if p.read_text(encoding="utf8") != data:
                raise ValueError("Frozen manifest changed: " + key)
        else:
            p.write_text(data, encoding="utf8")
    return digest(files)


def execute(out, items, identity, fn):
    signature = digest({"contract": "rd3-v1", "identity": identity, "inputs": items})
    freeze(out, {"identity.json": {"signature": signature, "identity": identity}})
    counts = Counter()
    for i, item in enumerate(items):
        key = f"{i:05}"
        p = out / (key + ".json")
        if p.exists():
            cached = json.loads(p.read_bytes())
            if (
                cached["signature"] != signature
                or cached["input"] != digest(item)
                or cached["digest"] != digest(cached["result"])
            ):
                raise ValueError("Receipt identity or result mismatch")
            counts["reused"] += 1
            continue
        if shutil.disk_usage(out).free < 500_000_000:
            raise OSError("Insufficient storage")
        lock = out / (key + ".running")
        with lock.open("x", encoding="utf8") as stream:
            stream.write(str(os.getpid()))
        try:
            start = time.monotonic()
            result = fn(item)
            store(
                p,
                {
                    "signature": signature,
                    "input": digest(item),
                    "digest": digest(result),
                    "elapsed": time.monotonic() - start,
                    "result": result,
                },
            )
            counts["completed"] += 1
        except Exception as e:
            store(
                out / f"{key}.error-{time.time_ns()}.json",
                {
                    "error": type(e).__name__,
                    "input": digest(item),
                    "signature": signature,
                },
            )
            counts["errors"] += 1
            raise
        finally:
            lock.unlink()
            store(
                out / "stats.json",
                {
                    "total": len(items),
                    **counts,
                    "at": time.time(),
                    "free_bytes": shutil.disk_usage(out).free,
                },
            )
    return [
        json.loads((out / f"{i:05}.json").read_bytes())["result"]
        for i in range(len(items))
    ]
