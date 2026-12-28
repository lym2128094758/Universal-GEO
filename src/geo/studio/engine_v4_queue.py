"""Private, versioned advisory review spool. Call from an existing scoped worker."""

import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from geo.studio.engine_v4_review import VERSION, digest, review_pair


def _read(path):
    return json.loads(path.read_text(encoding="utf8"))


def _atomic(path, payload):
    name = path.with_name(uuid4().hex + ".part")
    try:
        with name.open("x", encoding="utf8") as f:
            json.dump(payload, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        name.unlink(missing_ok=True)


class MachineQueue:
    """Use one private application directory. Tenant scope comes from the caller, never the document."""

    def __init__(self, root, tenant, authorized, *, adapter_version):
        if not tenant or not adapter_version or not callable(authorized):
            raise ValueError("missing review scope")
        self.authorized = authorized
        self.tenant = tenant
        self.root = Path(root) / digest(tenant)[:32]
        self.adapter_version = adapter_version
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key):
        if not re.fullmatch("[0-9a-f]{64}", key):
            raise ValueError("review key")
        return self.root / key

    def _permit(self, ticket):
        if self.authorized(self.tenant, ticket) is not True:
            raise PermissionError("review permission required")

    def submit(self, ticket, source, candidate, questions, *, flip=False):
        self._permit(ticket)
        payload = {
            "scope": digest(self.tenant),
            "source": source,
            "candidate": candidate,
            "questions": list(questions),
            "flip": bool(flip),
            "ticket": ticket,
            "version": VERSION,
            "adapter": self.adapter_version,
        }
        key = digest(payload)
        path = self._path(key)
        path.mkdir(exist_ok=True)
        if not (path / "input.json").exists():
            _atomic(path / "input.json", payload)
        if digest(_read(path / "input.json")) != key:
            raise ValueError("corrupt input")
        return key

    def _input(self, key):
        payload = _read(self._path(key) / "input.json")
        if digest(payload) != key or payload["scope"] != digest(self.tenant):
            raise ValueError("corrupt input")
        self._permit(payload["ticket"])
        return payload

    @contextmanager
    def _claim(self, path):
        # OS locks expire on worker death, unlike timestamp-based leases.
        import sys

        with (path / "claim.lock").open("a+b") as f:
            if not path.joinpath("claim.lock").stat().st_size:
                f.write(b"x")
                f.flush()
            f.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield

    def pending(self):
        for path in sorted(self.root.iterdir()):
            if (path / "input.json").is_file() and not (path / "frozen.json").exists():
                try:
                    self._input(path.name)
                except PermissionError:
                    continue
                yield path.name

    def get(self, key):
        payload = self._input(key)
        item = _read(self._path(key) / "frozen.json")
        if (
            item["key"] != key
            or item["digest"] != digest([key, item["result"]])
            or item["result"]["binding"]
            != digest([payload["source"], payload["candidate"], payload["questions"]])
        ):
            raise ValueError("changed result")
        if (
            item["result"]["approval"]
            or item["result"]["authorized_for_save"]
            or not item["result"]["machine_only"]
        ):
            raise ValueError("not an advisory result")
        return item["result"]

    def run(self, key, *, invoke=None, entail=None):
        path = self._path(key)
        with self._claim(path):
            item = self._input(key)
            target = path / "frozen.json"
            if target.exists():
                return self.get(key)
            if item["version"] != VERSION or item["adapter"] != self.adapter_version:
                raise ValueError("requires pinned worker")
            audit = path / ("attempt-" + uuid4().hex + ".json")
            start = time.time()
            try:
                r = review_pair(
                    item["source"],
                    item["candidate"],
                    item["questions"],
                    invoke=invoke,
                    entail=entail,
                    flip=item["flip"],
                )
                self._permit(item["ticket"])
                if any(r["roles"][k]["status"] == "NOT_RUN" for k in "ABC"):
                    raise RuntimeError("incomplete review")
                _atomic(target, {"result": r, "digest": digest([key, r]), "key": key})
            except Exception as e:
                _atomic(
                    audit,
                    {"started": start, "ended": time.time(), "error": type(e).__name__},
                )
                raise
            _atomic(
                audit, {"started": start, "ended": time.time(), "status": r["status"]}
            )
            return r

    def batch(self, keys, *, invoke=None, entail=None):
        """Return scheduled futures. A pinned device receives at most one task per batch at a time."""
        pool = ThreadPoolExecutor(max_workers=1)
        try:
            return {
                k: pool.submit(self.run, k, invoke=invoke, entail=entail)
                for k in dict.fromkeys(keys)
            }
        finally:
            pool.shutdown(wait=False)

    def export(self, keys):
        """Export verdicts and machine provenance only; never include raw text, ticket or notes."""
        return [
            {
                "ordinal": i,
                "version": r["version"],
                "status": r["status"],
                "machine_only": True,
                "human_review_needed": True,
                "decisions": {k: v["status"] for k, v in r["roles"].items()},
            }
            for i, r in enumerate(map(self.get, keys), 1)
        ]
