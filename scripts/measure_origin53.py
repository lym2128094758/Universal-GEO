"""Measure Python peak allocations in repeated verification of the same 12 MB fixture."""

import argparse
import io
import json
import tracemalloc
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from geo.studio.article import MAX_ARTICLE_IMPORT_BYTES, read_document
from geo.studio.objects27 import checked_origin, persist


def document(padding):
    data = io.BytesIO()
    with ZipFile(data, "w", ZIP_STORED) as z:
        z.writestr(
            ZipInfo("word/document.xml"),
            '<w:document xmlns:w="urn:test"><w:body>'
            "<w:p><w:r><w:t>合成原件验证。</w:t></w:r></w:p></w:body></w:document>",
        )
        entry = z.open(ZipInfo("fixture_padding.bin"), "w")
        with entry:
            n, remain = divmod(padding, 65536)
            for _ in range(n):
                entry.write(b"A" * 65536)
            entry.write(b"A" * remain)
    return data.getvalue()


def measure():
    raw = document(MAX_ARTICLE_IMPORT_BYTES - len(document(0)))
    assert len(raw) == MAX_ARTICLE_IMPORT_BYTES
    origin = read_document(raw, "docx")["origin"]
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        name = "合成核验"
        final = persist(root, name, raw, origin["sha256"])
        assert checked_origin(root, name, origin) == origin
        rows = []
        for _ in range(6):
            tracemalloc.start()
            t = perf_counter()
            try:
                assert checked_origin(root, name, origin) == origin
                rows.append(
                    {
                        "ms": round(1000 * (perf_counter() - t), 4),
                        "peak_python_bytes": tracemalloc.get_traced_memory()[1],
                    }
                )
            finally:
                tracemalloc.stop()
        with final.open("r+b") as file:
            file.seek(-32, 2)
            last = file.read(1)
            file.seek(-32, 2)
            file.write(bytes([last[0] ^ 1]))
        try:
            checked_origin(root, name, origin)
        except ValueError:
            damaged_rejected = True
        else:
            raise AssertionError("Cached origin accepted damaged bytes")
    return {
        "source_sha256": origin["sha256"],
        "input_bytes": len(raw),
        "verified_runs": len(rows),
        "samples": rows,
        "median_ms": median(x["ms"] for x in rows),
        "median_peak_python_bytes": median(x["peak_python_bytes"] for x in rows),
        "damaged_rejected": damaged_rejected,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    result = measure()
    with args.output.open("x", encoding="utf8") as out:
        json.dump(result, out, indent=2)
    print(
        result["input_bytes"], result["median_peak_python_bytes"], result["median_ms"]
    )


if __name__ == "__main__":
    main()
