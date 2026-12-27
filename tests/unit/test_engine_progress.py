"""A blocked scientific claim must not disable checks on engineering evidence."""

import json

import pytest

from scripts.engine_progress import NAMES, audit, init, read, sha, write


def test_stage_drift_even_when_human_review_missing(tmp_path, monkeypatch):
    from scripts.engine_progress import SPEC

    (tmp_path / SPEC.name).write_bytes(SPEC.read_bytes())
    monkeypatch.setattr("scripts.engine_progress.current", lambda: "123456789")
    init(tmp_path)
    stage = tmp_path / NAMES[0]
    data = read(stage / "acceptance.json")
    archive = stage / "source-123456789.zip"
    archive.write_bytes(b"test archive")
    write(
        stage / "snapshot.json",
        {"revision": "123456789", "archive_sha256": sha(archive)},
    )
    xml = stage / "full.xml"
    xml.write_text(
        "<testsuite>"
        + "".join(f'<testcase name="test{i}"/>' for i in range(1505))
        + "</testsuite>"
    )
    model = tmp_path / "model.json"
    model.write_text(json.dumps([1.0]))
    data.update(
        state="BLOCKED",
        source_revision="123456789",
        tested_revision="123456789",
        junit_sha256=sha(xml),
        tests={"passed": 1505, "skipped": 0, "failed": 0, "errors": 0},
        bindings={"model.json": sha(model)},
    )
    data["checks"]["engineering"] = "PASSED"
    write(stage / "acceptance.json", data)
    audit(tmp_path)
    model.write_text("[]")
    with pytest.raises(ValueError, match="model or data"):
        audit(tmp_path)
    model.write_text(json.dumps([1.0]))
    archive.write_bytes(b"changed")
    with pytest.raises(ValueError, match="snapshot"):
        audit(tmp_path)
    xml.write_text("<testsuite/>")
    with pytest.raises(ValueError, match="empty"):
        audit(tmp_path)
