import json
from sqlite3 import connect
from uuid import uuid4

from geo.infrastructure.llm.adapter import ModelError
from geo.infrastructure.llm.attempt_journal import AttemptJournal
from scripts.geo_model002_r1_run import save
from scripts.geo_model002_rate_limit import CODE, prepare_retry, retry_backup


def test_rate_limit_recovery_preserves_paid_and_unresolved_attempts(tmp_path):
    trace, paid, pending, rejected = (str(uuid4()) for _ in range(4))
    journal = AttemptJournal(tmp_path / "dispatch.sqlite3")
    failed_key = f"{trace}:limited:0"
    pending_key = f"{trace}:uncertain:0"
    paid_key = f"{trace}:paid:0"
    recovered_call = str(uuid4())
    recovered_key = f"{trace}:paid:1"
    journal.begin(failed_key, rejected)
    journal.failed(failed_key, ModelError(CODE, retryable=True))
    journal.begin(pending_key, pending)
    journal.begin(paid_key, paid)
    journal.begin(recovered_key, recovered_call)
    journal.failed(recovered_key, ModelError(CODE, retryable=True))
    with connect(journal.path) as db:
        db.execute("UPDATE attempts SET state='complete' WHERE key=?", (paid_key,))
    save(
        tmp_path / "ledger.json",
        [
            {
                "call_id": rejected,
                "trace_id": trace,
                "status": "released",
                "outcome": CODE,
                "charged_ink_points": 0,
            },
            {
                "call_id": paid,
                "trace_id": trace,
                "status": "settled",
                "outcome": "completed",
                "charged_ink_points": 1,
            },
            {
                "call_id": pending,
                "trace_id": trace,
                "status": "pending",
                "outcome": "unknown",
                "charged_ink_points": None,
            },
            {
                "call_id": recovered_call,
                "trace_id": trace,
                "status": "released",
                "outcome": CODE,
                "charged_ink_points": 0,
            },
        ],
    )
    case = tmp_path / "family" / "q1"
    save(case / "B-request.json", {"request": {"trace_id": trace}})
    save(case / "B.json", {"status": "FAILED", "reason": CODE})
    save(case / "C.json", {"status": "PASS", "raw": "已生成。"})
    save(
        case / "result.json",
        {"arms": {"B": {"status": "FAILED"}, "C": {"status": "PASS"}}},
    )

    prepare_retry(tmp_path)
    assert journal.lookup(failed_key) is None
    assert journal.lookup(pending_key).ambiguous
    assert not (case / "B.json").exists()
    assert json.loads(retry_backup(case / "B.json").read_bytes())["reason"] == CODE
    assert retry_backup(case / "result.json").is_file()
    assert (case / "C.json").is_file()
    with connect(journal.path) as db:
        current = dict(db.execute("SELECT key, state FROM attempts"))
    assert current[paid_key] == "complete"
    assert current[recovered_key] == "failed"
    assert current["released-429:" + failed_key] == "failed"
