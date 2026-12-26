from datetime import UTC, datetime, timedelta

from geo.build_strategy import execute
from geo.build_verify import verify
from geo.verification.independent_shadow import Evidence
from scripts.probe_table087 import ORIGINAL, QUOTES, fixture


def test_projection_never_replaces_the_source_digest_patch_or_freeze_checks():
    payload, _ = fixture()
    executed = execute("OP_04A", payload)
    candidate = executed["text"]
    ((start, end, after),) = executed["details"]["edits"]
    patch = {"start": start, "end": end, "before": ORIGINAL[start:end], "after": after}
    request = {
        "authorized": QUOTES,
        "source_sha256": payload["version"],
        "patches": [patch],
    }
    assert verify(ORIGINAL, candidate, **request)["status"] == "BLOCKED"
    scoped = verify(ORIGINAL, candidate, allow_parameter_table=True, **request)
    assert scoped["status"] == "PASS"
    assert scoped["candidate_sha256"] == executed["details"]["version"]
    assert scoped["table_projection"]["start"] == end
    assert (
        verify(
            ORIGINAL,
            candidate,
            allow_parameter_table=True,
            frozen=[[start, end]],
            **request,
        )["status"]
        == "BLOCKED"
    )
    for update in (
        {"source_sha256": "incorrect"},
        {"patches": [patch | {"after": "corrupt"}]},
        {"authorized": QUOTES[:1]},
        {"patches": None},
    ):
        evidence = verify(
            ORIGINAL, candidate, allow_parameter_table=True, **(request | update)
        )
        assert evidence["status"] == "BLOCKED" and "table_projection" not in evidence
    now = datetime(2026, 12, 26, tzinfo=UTC)
    expired = [
        Evidence(quote.encode(), f"synthetic:{i}", True, now - timedelta(days=2), now)
        for i, quote in enumerate(QUOTES)
    ]
    assert (
        verify(
            ORIGINAL,
            candidate,
            allow_parameter_table=True,
            as_of=now,
            **(request | {"authorized": expired}),
        )["status"]
        == "BLOCKED"
    )
