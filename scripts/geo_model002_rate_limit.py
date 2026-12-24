"""Reopen only provider-rejected, zero-charge WP07 attempts once."""

import json
from contextlib import closing
from pathlib import Path
from sqlite3 import connect

CODE = "ERR_PROVIDER_HTTP_429"
ARCHIVED_KEY = "released-429:"
BACKUP_SUFFIX = ".provider-429.json"


def retry_backup(file: Path) -> Path:
    return file.with_suffix(BACKUP_SUFFIX)


def _backup(file):
    if not file.exists():
        return
    backup = retry_backup(file)
    if backup.exists():
        backup = file.with_suffix(f".provider-429-{file.stat().st_mtime_ns}.json")
    file.replace(backup)


def execution_key(file):
    revisions = len(list(file.parent.glob(f"{file.stem}.provider-429*.json")))
    if revisions > 1:
        return f"pilot002-429-recovery-{revisions}"
    return "pilot002-429-recovery" if revisions else "pilot002"


def prepare_retry(root, *, query_key=None):
    """Run under the batch lock. A recovery never discards a paid attempt."""
    journal = root / "dispatch.sqlite3"
    ledger = root / (f"ledger-{query_key}.json" if query_key else "ledger.json")
    if not journal.exists() or not ledger.exists():
        return
    released = {
        row["call_id"]: row["trace_id"]
        for row in json.loads(ledger.read_bytes())
        if row["status"] == "released"
        and row["outcome"] == CODE
        and row["charged_ink_points"] is not None
        and float(row["charged_ink_points"]) == 0
    }
    with closing(connect(journal)) as db, db:
        rows = db.execute("SELECT key,ledger_id,payload,state FROM attempts").fetchall()
        protected = {
            key.rsplit(":", 1)[0]
            for key, _, _, state in rows
            if state in {"complete", "pending", "unknown"}
        }
        already = {
            key.removeprefix(ARCHIVED_KEY)
            for key, _, _, _ in rows
            if key.startswith(ARCHIVED_KEY)
        }
        traces = set()
        for key, call, payload, state in rows:
            if (
                state != "failed"
                or call not in released
                or json.loads(payload)[0] != CODE
            ):
                continue
            if key.startswith(ARCHIVED_KEY):
                traces.add(released[call])
            elif key.rsplit(":", 1)[0] not in protected:
                archive_key = ARCHIVED_KEY + (
                    f"{call}:{key}" if key in already else key
                )
                db.execute(
                    "UPDATE attempts SET key=? WHERE key=? AND state='failed'",
                    (archive_key, key),
                )
                traces.add(released[call])
    for request in root.glob("*/*/*-request.json"):
        if query_key and request.parent.name != query_key:
            continue
        if request.name not in {"B-request.json", "C-request.json"}:
            continue
        arm = request.name[0]
        trace = json.loads(request.read_bytes())["request"]["trace_id"]
        path = request.parent / (arm + ".json")
        if (
            trace in traces
            and path.exists()
            and json.loads(path.read_bytes()).get("reason") == CODE
        ):
            _backup(request.parent / "result.json")
            _backup(path)
    for file in root.glob("*/*/execution-*.json"):
        if ".provider-429" in file.name or (
            query_key and file.parent.name != query_key
        ):
            continue
        receipt = json.loads(file.read_bytes())["receipt"]
        if receipt["trace_id"] in traces and receipt.get("failure_reason") == CODE:
            _backup(file.parent / "result.json")
            _backup(file)
    for request in root.glob("*/review-request.json"):
        trace = json.loads(request.read_bytes())["request"]["trace_id"]
        result = request.with_name("review.json")
        if (
            trace in traces
            and result.exists()
            and json.loads(result.read_bytes()).get("reason") == CODE
        ):
            _backup(result)
    print(
        f"429 恢复预检 · {root.name} · {len(traces)} 个曾明确拒绝的跟踪记录", flush=True
    )
