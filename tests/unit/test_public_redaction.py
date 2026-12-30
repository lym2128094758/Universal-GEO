from geo.infrastructure.storage.public_redaction import audit_public_projection


def test_public_projection_accepts_aggregate_metadata():
    audit = audit_public_projection({"route": "GEO", "count": 10, "sha256": "abc"})
    assert audit.passed
    assert audit.checked_fields == 3


def test_public_projection_fails_closed_on_sensitive_fields_and_pii():
    audit = audit_public_projection(
        {"response": "private", "reviewer": "a@example.com"}
    )
    assert not audit.passed
    assert {finding.code for finding in audit.findings} == {"PRIVATE_FIELD", "EMAIL"}


def test_storage_rejects_paths_and_bearer_values():
    for value in ("/home/example", "Z:/example", "Bearer synthetic"):
        assert not audit_public_projection({"note": value}).passed


def test_sample_requires_coverage(tmp_path):
    import pytest

    from scripts.geo001_acceptance import sample

    (tmp_path / "retest-start").write_text("2026-12-30T01:00:01")
    (tmp_path / "retest-end").write_text("2026-12-30T01:00:03")
    a = 8 * 1024**3

    def samples(interval):
        (tmp_path / "peaks.csv").write_text(
            "".join(f"2026-12-30T01:00:{i:02d},{a},{a - i},{a}\n" for i in interval)
        )

    samples([0, 2, 4])
    assert sample(tmp_path)["drives"]["project"]["max_drawdown_from_start"] == 4
    samples([0, 2, 15])
    with pytest.raises(ValueError):
        sample(tmp_path)
