"""Local smoke and resource probe. Fixture documents are generated, never retrieved."""

import argparse
import base64
import json
from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter, sleep
from uuid import uuid4

import httpx

from geo.build_lab import default_config
from geo.studio.service import DEMO, ROOT


def run(client, fixtures):
    start = perf_counter()

    def post(endpoint, **args):
        return client.post("/api/" + endpoint, json=args).raise_for_status().json()

    def get(endpoint, **args):
        return client.get("/api/" + endpoint, params=args).raise_for_status().json()

    status = get("system")
    assert status["external"] is False and status["db"] == "geo_offline"
    space = "离线复验-" + uuid4().hex[:8]
    post("projects", name=space, description="仅合成输入，不发布")
    metrics = {
        "startup_ms": int((ROOT / "startup-ms.txt").read_text().strip()),
        "system": status,
        "documents": {},
    }
    for fmt in ("docx", "pdf", "html", "markdown", "text", "table", "snapshot", "rich"):
        if fmt in ("docx", "pdf"):
            raw = (fixtures / ("demo." + fmt)).read_bytes()
        elif fmt in ("rich", "snapshot", "html"):
            raw = b"<h1>Test</h1><p>Demo 2026</p>"
        else:
            raw = DEMO["text"].encode()
        data = post(
            "import", space=space, data=base64.b64encode(raw).decode(), format=fmt
        )
        assert data["text"].strip()
        ir = post("diagnose", **data)
        assert len(ir["features"]) == 20 and ir["Block"]
        metrics["documents"][fmt] = {
            "source_bytes": len(raw),
            "chars": len(data["text"]),
            "blocks": len(ir["Block"]),
            "hash": data["origin"]["sha256"],
        }
    post("save", space=space, name=DEMO["name"], kind="article", body=DEMO)
    query = []
    for _ in range(15):
        then = perf_counter()
        get("project", space=space)
        query.append((perf_counter() - then) * 1000)
    metrics.update(query_median_ms=median(query), query_max_ms=max(query))
    long_text = (DEMO["text"] + "\n\n") * 44
    t = perf_counter()
    doc = post("diagnose", text=long_text)
    metrics.update(
        long_chars=len(long_text),
        long_ms=(perf_counter() - t) * 1000,
        long_blocks=len(doc["Block"]),
    )
    payload = {**DEMO, "revision": 1, "algorithm": "ROLLING_H2"}
    batch = {
        "article": payload,
        "diagnosis": payload,
        "optimize": payload,
        "experiment": default_config(),
        "lifecycle": {},
        "metrics": {},
        "train": {"seed": 123},
        "dataset": {},
        "report": {},
    }
    mark = perf_counter()
    ids = {k: post("jobs", space=space, kind=k, payload=v) for k, v in batch.items()}
    while perf_counter() - mark < 100:
        rows = get("jobs", space=space)
        if all(r["status"] in ("done", "failed") for r in rows):
            break
        sleep(0.2)
    metrics["batch_s"] = perf_counter() - mark
    metrics["jobs"] = {}
    moments = []
    for kind, uid in ids.items():
        r = get("jobs/" + uid, space=space)
        assert r["status"] == "done", (kind, r["error"])
        a, b = (datetime.fromisoformat(x["ts"]) for x in r["events"][-2:])
        metrics["jobs"][kind] = round((b - a).total_seconds() * 1000, 2)
        moments.extend([(a, 1), (b, -1)])
    total = peak = 0
    for _, inc in sorted(moments):
        total += inc
        peak = max(peak, total)
    metrics["parallel"] = peak
    bak = post("backup", space=space)
    assert bak["objects_verified"] >= 4 and bak["restore"] == "TEMP_TABLE_MATCH"
    metrics["backup"] = {k: v for k, v in bak.items() if k != "file"}
    metrics["elapsed_s"] = perf_counter() - start
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("fixtures", type=Path)
    args = parser.parse_args()
    with httpx.Client(
        base_url="http://127.0.0.1:8763", trust_env=False, timeout=100
    ) as client:
        print(json.dumps(run(client, args.fixtures), ensure_ascii=False, indent=2))
