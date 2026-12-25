"""Measure repeated verification against local synthetic study files. No user articles."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from geo.studio import article, objects27
from geo.studio.flow import export
from geo.studio.objects27 import checked_origin, persist


def measure(data, fmt, reuse):
    space = "离线合成资料"
    origin = article.read_document(data, fmt)["origin"]
    samples = []
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        final = persist(root, space, data, origin["sha256"])
        with patch.object(
            article, "read_document", wraps=article.read_document
        ) as reader:
            for _ in range(6):
                if not reuse:
                    with objects27._ORIGIN_LOCK:
                        objects27._ORIGINS.clear()
                now = perf_counter()
                match = checked_origin(root, space, origin)
                samples.append(round(1000 * (perf_counter() - now), 4))
                if match != origin:
                    raise ValueError("origin mismatch")
            count = reader.call_count
        final.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        try:
            checked_origin(root, space, origin)
        except ValueError:
            damaged = True
        else:
            raise ValueError("corrupt source accepted")
        return {
            "format": fmt,
            "reuse": reuse,
            "bytes": len(data),
            "regions": len(origin["positions"]),
            "reads": len(samples),
            "parses": count,
            "times_ms": samples,
            "repeat_median_ms": median(samples[1:]),
            "damaged_rejected": damaged,
            "input_sha256": sha256(data).hexdigest(),
        }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("study", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    data = (args.study / "合成检索实验.pdf").read_bytes()
    samples = [(data, "pdf")]
    for n in [10, 2000]:
        text = "\n".join(f"第{i}条 预约图书馆自习座位需携带借阅证。" for i in range(n))
        samples.append((export({"text": text}, "docx"), "docx"))
    results = []
    for raw, fmt in samples:
        for enabled in [False, True]:
            result = measure(raw, fmt, enabled)
            if result["parses"] != (1 if enabled else 6):
                raise ValueError("unexpected parser invocations")
            results.append(result)
        if results[-1]["input_sha256"] != results[-2]["input_sha256"]:
            raise ValueError("pair mismatch")
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(results, stream, indent=2)
    print(
        [
            (r["format"], r["regions"], r["parses"], r["repeat_median_ms"])
            for r in results
        ]
    )


if __name__ == "__main__":
    main()
