"""Durable dispatch journal for a single isolated research batch."""

import json
from contextlib import closing
from pathlib import Path
from sqlite3 import connect

from geo.infrastructure.llm.adapter import LLMRequest, LLMResponse, Model, ModelError
from geo.infrastructure.llm.authorization import request_fingerprint


class AttemptJournal:
    def __init__(self, path: Path):
        self.path = path
        with closing(connect(path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS attempts (
                    key TEXT PRIMARY KEY,
                    ledger_id TEXT NOT NULL UNIQUE,
                    state TEXT NOT NULL CHECK (state IN ('pending','complete','failed','unknown')),
                    payload TEXT
                )
            """)

    def key(self, request: LLMRequest, model: Model, schema: dict | None, attempt: int):
        return f"{request.trace_id}:{request_fingerprint(request, model, schema)}:{attempt}"

    def lookup(self, key: str) -> LLMResponse | ModelError | None:
        with closing(connect(self.path)) as db:
            row = db.execute(
                "SELECT state,payload FROM attempts WHERE key=?", (key,)
            ).fetchone()
        if row is None:
            return None
        state, payload = row
        if state == "complete":
            return LLMResponse.model_validate_json(payload)
        if state == "failed":
            code, retryable, retry_after = json.loads(payload)
            return ModelError(code, retryable=retryable, retry_after=retry_after)
        return ModelError("ERR_DISPATCH_RECONCILIATION_REQUIRED", ambiguous=True)

    def begin(self, key, ledger_id):
        with closing(connect(self.path)) as db, db:
            created = db.execute(
                "INSERT OR IGNORE INTO attempts VALUES (?,?,'pending',NULL)",
                (key, str(ledger_id)),
            ).rowcount
        if not created:
            raise ModelError("ERR_DISPATCH_ALREADY_CLAIMED")

    def _finish(self, key, state, payload):
        with closing(connect(self.path)) as db, db:
            result = db.execute(
                "UPDATE attempts SET state=?,payload=? WHERE key=? AND state='pending'",
                (state, payload, key),
            )
            if result.rowcount != 1:
                raise RuntimeError("Lost dispatch journal claim.")

    def complete(self, key, response):
        self._finish(key, "complete", response.model_dump_json())

    def failed(self, key, error):
        self._finish(
            key,
            "unknown" if error.ambiguous else "failed",
            json.dumps([error.code, error.retryable, error.retry_after]),
        )
