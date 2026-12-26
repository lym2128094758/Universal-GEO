"""Exercise atomic learning snapshot publication and legacy recovery."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import pytest

from geo.build_learning import synthetic, warehouse


def test_unpublished_failure_is_retryable(tmp_path, monkeypatch):
    snapshot = synthetic()
    write = warehouse._write_export

    def interrupted(data, directory):
        write(data, directory)
        raise OSError("synthetic interruption before verification")

    with monkeypatch.context() as patch:
        patch.setattr(warehouse, "_write_export", interrupted)
        with pytest.raises(OSError, match="synthetic interruption"):
            warehouse.export_local(snapshot, tmp_path)
    assert not list(tmp_path.iterdir())
    assert warehouse.export_local(snapshot, tmp_path)["verified_rows"] == 144


@pytest.mark.parametrize("lost", ("samples.parquet", "samples.duckdb"))
def test_repair_preserves_verified_legacy_component(tmp_path, lost):
    snapshot = synthetic()
    folder = Path(warehouse.export_local(snapshot, tmp_path)["directory"])
    (tmp_path / folder / lost).unlink()
    (surviving,) = (p for p in (tmp_path / folder).iterdir() if p.is_file())
    contents = surviving.read_bytes()
    assert warehouse.export_local(snapshot, tmp_path)["verified_rows"] == 144
    assert (tmp_path / folder / lost).is_file()
    assert surviving.read_bytes() == contents


def test_concurrent_exports_converge_without_partial_files(tmp_path):
    snapshot = synthetic()
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [
            pool.submit(warehouse.export_local, snapshot, tmp_path) for _ in range(2)
        ]
        a, b = (job.result() for job in jobs)
    assert a == b and a["verified_rows"] == 144
    [folder] = tmp_path.iterdir()
    assert {file.name for file in folder.iterdir()} == {
        "samples.duckdb",
        "samples.parquet",
    }


def test_corrupted_lookup_columns_are_refused_without_replacement(tmp_path):
    snapshot = synthetic()
    folder = Path(warehouse.export_local(snapshot, tmp_path)["directory"])
    database = tmp_path / folder / "samples.duckdb"
    parquet = tmp_path / folder / "samples.parquet"
    original = parquet.read_bytes()
    with duckdb.connect(str(database)) as conn:
        conn.execute("UPDATE samples SET split='test' WHERE split='train'")
    with pytest.raises(ValueError, match="Export index mismatch"):
        warehouse.export_local(snapshot, tmp_path)
    assert parquet.read_bytes() == original
