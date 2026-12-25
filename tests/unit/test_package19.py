import json

import pytest

from scripts.package19 import bundle, digest, restore
from scripts.rerun19 import validate


@pytest.mark.parametrize(
    ("raw", "target"),
    [(b"a\r\nb", b"a\nb"), (b"a\nb", b"a\r\nb"), (b"a\r\nb\nc", b"a\r\nb\nc")],
)
def test_restore_exact_source(raw, target):
    assert restore(raw, digest(target)) == target
    with pytest.raises(ValueError):
        restore(raw, digest(target + b" "))


def test_frozen_manifest_checked_before_exec(tmp_path):
    (tmp_path / "reproduction").mkdir()
    (tmp_path / "reproduction/lock.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="unexpected study manifest"):
        bundle(tmp_path, tmp_path / "out.zip")
    assert not (tmp_path / "out.zip").exists()


@pytest.mark.parametrize("mode", ["extra", "deleted", "modified", "unlocked"])
def test_detect_damaged_runtime(tmp_path, mode):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    src = runtime / "program.py"
    src.write_bytes(b"print(1)")
    repro = tmp_path / "reproduction"
    repro.mkdir()
    lock = repro / "lock.json"
    lock.write_text(
        json.dumps(
            {"code": {"source_sha256": {"program.py": digest(src.read_bytes())}}}
        ),
        encoding="utf8",
    )

    def save():
        (tmp_path / "files.json").write_text(
            json.dumps(
                {
                    "reproduction/lock.json": digest(lock.read_bytes()),
                    "runtime/program.py": digest(src.read_bytes()),
                }
            ),
            encoding="utf8",
        )

    save()
    assert validate(tmp_path) == repro
    if mode == "extra":
        (runtime / "other.py").write_bytes(b"")
    elif mode == "deleted":
        src.unlink()
    else:
        src.write_bytes(b"print(2)")
        if mode == "unlocked":
            save()
    with pytest.raises(ValueError):
        validate(tmp_path)
