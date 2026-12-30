"""Recheck retained archives, emit fixed fields only. No cleanup operations."""

import csv
import hashlib
import json
import sys
import zipfile
from pathlib import Path


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check(root, archive):
    def rows(file):
        with (root / file).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    ledger = rows("cleanup-ledger.csv")
    mapping = rows("duplicate-zip-path-map.csv")
    allowed = {
        "historical-venv-batch",
        "temporary-regression-dir",
        "cache",
        "duplicate-handoff-zip",
    }
    items = []
    for r in ledger:
        if r["Result"] == "deleted" and r["ProcessingType"] in allowed:
            items.append([r["ProcessingType"], int(r["ItemCount"]), int(r["Bytes"])])
        elif r["Result"] != "deleted-count-not-persisted":
            raise ValueError("unreviewed ledger category")
    copies = []
    for r in mapping:
        if Path(r["RemovedPath"]).exists():
            raise ValueError("duplicate reappeared")
        path = Path(r["RetainedPath"]).resolve(strict=True)
        if not path.is_relative_to(archive.resolve()) or path.suffix.lower() != ".zip":
            raise ValueError("archive boundary")
        if (
            path.stat().st_size != int(r["Bytes"])
            or digest(path) != r["SHA256"].lower()
        ):
            raise ValueError("archive identity")
        with zipfile.ZipFile(path) as z:
            if z.testzip() is not None:
                raise ValueError("CRC")
        copies.append(path.stat().st_size)
    if ["duplicate-handoff-zip", len(copies), sum(copies)] not in items or len(
        {r["RemovedPath"] for r in mapping}
    ) != len(copies):
        raise ValueError("duplicate mapping")
    checks = {
        r["Check"]: r["Result"]
        for r in json.loads((root / "validation.json").read_text(encoding="utf-8-sig"))
    }
    (model,) = (archive / "model-cache").rglob("*.gguf")
    if digest(model) != checks["model_sha256"].lower():
        raise ValueError("model drift")
    if not items or not copies or any(v < 0 for _, n, size in items for v in (n, size)):
        raise ValueError("incomplete ledger")
    return {
        "removed_duplicates_absent": len(copies),
        "categories": items,
        "recorded_bytes": sum(r[2] for r in items),
        "unrecorded_cache_bytes": None,
        "retained_zip_sha256_crc": len(copies),
        "model_digest_verified": True,
        "prior_validation": {
            k: checks[k] is True
            for k in (
                "formal_python",
                "archive_index",
                "research_index",
                "storage_config",
                "storage_script",
                "github_sync_script",
                "studio_process_absent",
            )
        },
        "input_sha256": {
            p: list(bytes.fromhex(digest(root / p)))
            for p in (
                "cleanup-ledger.csv",
                "duplicate-zip-path-map.csv",
                "validation.json",
                "final-audit.json",
            )
        },
    }


if __name__ == "__main__":
    print(json.dumps(check(*map(Path, sys.argv[1:])), indent=2))
