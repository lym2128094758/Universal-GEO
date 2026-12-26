"""Fetch BUILD-117's licensed public inputs and verify their frozen fingerprints."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlparse

import httpx

MANIFEST = (
    Path(__file__).resolve().parents[1] / "research/corpus/real-source-build117.json"
)


def matches(path, receipt):
    if not path.is_file() or path.stat().st_size != receipt["size"]:
        return False
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest() == receipt["sha256"]


def download(root, receipt):
    url = urlparse(receipt["url"])
    if url.scheme != "https" or url.hostname not in (
        "raw.githubusercontent.com",
        "huggingface.co",
    ):
        raise ValueError("unexpected distribution host")
    target = (root / receipt["source"] / receipt["path"]).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError("path must remain in the raw data directory")
    if matches(target, receipt):
        return
    if target.exists():
        raise ValueError(f"frozen input differs: {target.name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        dir=target.parent, suffix=".partial", delete=False
    ) as temporary:
        staging = Path(temporary.name)
        try:
            with httpx.stream(
                "GET", receipt["url"], follow_redirects=True, timeout=90
            ) as response:
                response.raise_for_status()
                for chunk in response.iter_bytes(chunk_size=1 << 20):
                    temporary.write(chunk)
                    if temporary.tell() > receipt["size"]:
                        raise ValueError("source size grew")
            temporary.close()
            if not matches(staging, receipt):
                raise ValueError("distribution hash or size changed")
            staging.rename(target)
        finally:
            temporary.close()
            staging.unlink(missing_ok=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("raw", type=Path)
    options = cli.parse_args()
    items = json.loads(MANIFEST.read_text(encoding="utf8"))["raw_source_manifest"]
    with ThreadPoolExecutor(max_workers=6) as pool:
        tuple(pool.map(lambda item: download(options.raw, item), items))
    (options.raw / "downloads.json").write_text(
        json.dumps(items, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
