import io
from zipfile import ZipFile

import pytest

from scripts.verify_release34 import digest, manifest, verify


@pytest.mark.parametrize(
    "change", ["extra", "missing", "modified", "alias", "unsafe", "repeat"]
)
def test_zip_manifest_rejects_missing_ambiguous_or_damaged_evidence(change):
    entries = {"test/sample.csv": b"ok"}
    record = digest(b"ok") + "  test/sample.csv\n"
    if change == "extra":
        entries["extra.txt"] = b"extra"
    elif change == "missing":
        entries.clear()
    elif change == "modified":
        entries["test/sample.csv"] = b"changed"
    elif change == "alias":
        entries["Test/Sample.csv"] = b"same name"
    elif change == "unsafe":
        entries["../invalid"] = b"rejected"
    elif change == "repeat":
        record *= 2
    data = io.BytesIO()
    with ZipFile(data, "w") as z:
        for name, value in entries.items():
            z.writestr(name, value)
        z.writestr("SHA256SUMS.txt", record)
    with ZipFile(data) as z, pytest.raises(ValueError):
        manifest(z)


def test_external_digest_checked_before_unpack(tmp_path):
    path = tmp_path / "bundle.zip"
    path.write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="outer file differs"):
        verify(path, digest(b"known"))
