"""Synthetic-only DR2 differential drill. Never accepts a real snapshot directory."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

from geo.studio.dr2 import DB, fingerprint, inspect_manifest
from geo.studio.increment13 import create_delta, restore_delta, verify_delta


def mock_full(root, *, updated=False, block_size=4096):
    folder = root / uuid4().hex
    folder.mkdir(parents=True)
    base = b"fixed-synthetic-object\n" * block_size
    extra = b"added" if updated else b"retired"
    payloads = {
        "database/geo_studio.records.copy": b"one\tv1\n"
        + (b"two\tv2\n" if updated else b""),
        "database/public.alembic_version.copy": b"0026_studio\n",
        "database/geo_studio.events.copy": b"event\t1\n",
        f"objects/study/{sha256(base).hexdigest()}": base,
        f"objects/study/{sha256(extra).hexdigest()}": extra,
        "runs/study/report.txt": b"new" if updated else b"old",
        "configs/studio_lab_synthetic.json": b'{"local":true}',
    }
    data = {}
    files = {}
    tables = {}
    for name, content in payloads.items():
        path = folder / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(content)
        digest = sha256(content).hexdigest()
        if name.startswith("database/"):
            table = name.removeprefix("database/").removesuffix(".copy")
            data[table] = {"sha256": digest, "rows": content.count(b"\n")}
            schema, relation = table.split(".")
            tables[table] = {"schema": schema, "name": relation}
        else:
            files[name] = digest
    manifest = {
        "id": folder.name,
        "database": DB,
        "created": "2026-01-02T00:00:00Z" if updated else "2026-01-01T00:00:00Z",
        "metadata": {
            "version": "0026_studio",
            "tables": tables,
            "extensions": {},
            "server": "synthetic",
        },
        "sequences": {"geo_studio.events_seq": [2 if updated else 1, True]},
        "data": data,
        "files": files,
    }
    path = folder / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    (folder / "manifest.sha256").write_text(fingerprint(path), encoding="ascii")
    return folder


def signatures(folder):
    return {
        p.relative_to(folder).as_posix(): fingerprint(p)
        for p in folder.rglob("*")
        if p.is_file()
    }


def drill():
    with TemporaryDirectory(prefix="geo-synthetic-dr13-") as tmp:
        root = Path(tmp)
        base = mock_full(root / "full", block_size=65536)
        target = mock_full(root / "full", updated=True, block_size=65536)
        baseline, expected = signatures(base), signatures(target)
        start = perf_counter()
        created = create_delta(base, target, root / "diff")
        delta = root / "diff" / created["id"]
        pin = created["sha256"]
        create_ms = (perf_counter() - start) * 1000
        start = perf_counter()
        if verify_delta(base, delta, expected_sha256=pin) != created:
            raise RuntimeError("delta verification output mismatch")
        verify_ms = (perf_counter() - start) * 1000
        start = perf_counter()
        result = restore_delta(base, delta, root / "restored", expected_sha256=pin)
        restore_ms = (perf_counter() - start) * 1000
        full = root / "restored" / result["target_id"]
        if not (
            signatures(full) == expected == signatures(target)
            and signatures(base) == baseline
            and inspect_manifest(full) == inspect_manifest(target)
        ):
            raise RuntimeError("restored file or original snapshot mismatch")
        all_bytes = sum(p.stat().st_size for p in delta.rglob("*") if p.is_file())
        target_bytes = sum(p.stat().st_size for p in target.rglob("*") if p.is_file())
        stats = {
            "source": "SYNTHETIC_DR2_FILES",
            "database_restored": False,
            "database_connections": 0,
            "original_snapshots_unchanged": True,
            "restored_files": len(expected),
            "all_files_equal": True,
            "manifest_verified": True,
            "created_ms": create_ms,
            "verified_ms": verify_ms,
            "restored_ms": restore_ms,
            "full_directory_bytes": target_bytes,
            "delta_directory_bytes": all_bytes,
            "reduction_fraction": 1 - all_bytes / target_bytes,
            **{
                k: result[k]
                for k in (
                    "copied_bytes",
                    "full_bytes",
                    "changed",
                    "reused",
                    "removed",
                    "verified",
                )
            },
        }
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    file = args.output / "差异还原.json"
    if file.exists():
        raise FileExistsError("choose an unused evidence directory")
    stats = drill()
    with file.open("x", encoding="utf8") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=2)
    print(stats)


if __name__ == "__main__":
    main()
