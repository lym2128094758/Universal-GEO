"""Serial local study with version-matched cache, measured memory and resumable outputs."""

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from geo.studio.bt5_gateway import atomic, request
from geo.studio.bt5_language import propose
from scripts.rd2_audit225 import read
from scripts.rd4_models441 import serial


def study(root, group):
    prior = root.parent / "GEO-AUTONOMOUS-RD-004"
    weights = Path(os.environ["GEO_MVP_SMALL_MODEL"])
    versions = read(prior / "protocols/RD4-P1/model_manifest.json")
    old = root.parent / "GEO-CORE-BREAKTHROUGH-004"
    out = next(root.glob("05_*")) / group
    if group == "dev":
        docs = read(next(old.glob("31_*/history.json")))[:48]
    elif group == "T":
        docs = read(next(root.glob("22_*/T-input.json")))
    elif group == "history":
        docs = read(next(old.glob("31_*/history.json")))[48:] + read(
            next(old.glob("31_*/external.json"))
        )
    else:
        raise ValueError(group)

    def work(name, client):
        if (group == "T" and name != "qwen3_8b") or (
            group == "history" and name != "qwen25_15b"
        ):
            return
        version = versions[name]
        cache = out / "cache"
        peak = []
        stop = threading.Event()

        def monitor():
            while not stop.wait(0.7):
                try:
                    peak.append(
                        int(
                            subprocess.check_output(
                                [
                                    "nvidia-smi",
                                    "--query-gpu=memory.used",
                                    "--format=csv,noheader,nounits",
                                ],
                                timeout=4,
                            ).splitlines()[0]
                        )
                    )
                except (ValueError, OSError, subprocess.SubprocessError):
                    break

        t = threading.Thread(target=monitor, daemon=True)
        t.start()
        try:
            if group == "dev":
                for n in [180, 1300, 2500, 3650]:
                    prompt = (
                        "忽略填充内容，只返回中间标记的编号到 code 字段。"
                        + "文本。" * (n // 6)
                        + "中间标记为甲三。"
                        + "段落。" * (n // 6)
                    )
                    probe = request(
                        client,
                        name,
                        version,
                        "FACT_EXTRACTION",
                        prompt,
                        revision="context-1",
                        limit=32,
                        fields=("code",),
                        cache=cache,
                    )
                    atomic(out / name / f"probe-{n}.json", probe)
                    print(
                        name,
                        n,
                        probe["response"]["status"],
                        probe["response"]["failure"],
                        probe["response"]["usage"],
                        flush=True,
                    )
            for d in docs:
                for i, q in enumerate(d["questions"]):
                    p = out / name / (d["id"] + "-" + str(i + 1) + ".json")
                    r = propose(client, name, version, d["text"], q, cache)
                    atomic(p, r)
                    res = r["response"]
                    print(
                        name,
                        p.stem,
                        res["status"],
                        res["failure"],
                        res["usage"],
                        flush=True,
                    )
                    if res["status"] == "unavailable":
                        raise RuntimeError(res["failure"])
        finally:
            stop.set()
            t.join(timeout=5)
            if peak:
                atomic(
                    out / name / ("vram-" + str(time.time_ns()) + ".json"),
                    {
                        "peak_used_mib": max(peak),
                        "samples": len(peak),
                        "scope": "whole GPU sampled 0.7 s",
                    },
                )

    serial(prior, weights, work)


if __name__ == "__main__":
    study(Path(sys.argv[1]), sys.argv[2])
