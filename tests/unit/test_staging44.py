import os
import subprocess
import sys
from hashlib import sha256
from time import monotonic, sleep, time

from geo.studio.dr2 import files
from geo.studio.objects27 import STAGING_REVIEW_AGE, persist, staging_status


def test_forced_process_exit_leaves_only_staging_metadata(tmp_path):
    payload = b"synthetic rehearsal, no user content"
    program = """
from pathlib import Path
from threading import Event
from hashlib import sha256
import sys

from geo.studio import objects27

root = Path(sys.argv[1])
raw = sys.argv[2].encode()

def pause_before_publish(temp, final):
    print("staged", flush=True)
    Event().wait()

objects27.publish = pause_before_publish
objects27.persist(root, "isolated", raw, sha256(raw).hexdigest())
"""
    ready = tmp_path / "probe.log"
    with ready.open("wb") as stream:
        child = subprocess.Popen(
            [sys.executable, "-c", program, str(tmp_path), payload.decode()],
            stdout=stream,
            stderr=stream,
        )
        try:
            deadline = monotonic() + 15
            while b"staged" not in ready.read_bytes():
                assert child.poll() is None and monotonic() < deadline
                sleep(0.05)
        finally:
            # Only this fixture's subprocess is intentionally terminated.
            child.kill()
            child.wait(timeout=10)

    (part,) = (tmp_path / "incoming").iterdir()
    stamp = time()
    assert part.read_bytes() == payload
    assert staging_status(tmp_path, now=stamp)["review_files"] == 0
    os.utime(part, (stamp - STAGING_REVIEW_AGE, stamp - STAGING_REVIEW_AGE))
    result = staging_status(tmp_path, now=stamp + 1)
    assert result == {
        "status": "OK",
        "files": 1,
        "bytes": len(payload),
        "review_files": 1,
        "review_bytes": len(payload),
        "age_seconds": STAGING_REVIEW_AGE,
        "skipped": 0,
        "evidence": "LOCAL_METADATA",
    }
    assert not any(k.startswith(("incoming/", "objects/")) for k in files(tmp_path))
    original = persist(tmp_path, "isolated", payload, sha256(payload).hexdigest())
    assert original.read_bytes() == payload and part.read_bytes() == payload
    assert sum(k.startswith("objects/") for k in files(tmp_path)) == 1


def test_staging_status_ignores_unrelated_files_and_directories(tmp_path):
    assert staging_status(tmp_path)["files"] == 0
    folder = tmp_path / "incoming"
    folder.mkdir()
    (folder / "manual.txt").write_text("outside import", encoding="utf8")
    (folder / "article-ab.part").mkdir()
    result = staging_status(tmp_path)
    assert result["files"] == 0 and result["skipped"] == 1
    assert "manual.txt" not in repr(result)


def test_staging_reports_unavailable_counts_for_non_directory(tmp_path):
    (tmp_path / "incoming").write_text("unexpected", encoding="utf8")
    assert staging_status(tmp_path) == {"status": "UNAVAILABLE"}
