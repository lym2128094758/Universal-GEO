"""Lock two historical development panels from visible FIX-001 designs only."""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

FIELDS = ("id", "text", "questions", "sector")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def lock(path, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    if path.is_file():
        if path.read_bytes() != data:
            raise ValueError(f"frozen output drift: {path.name}")
    else:
        with path.open("xb") as f:
            f.write(data)
    return digest(data)


def panels(rows):
    expected = [f"F{i:03}" for i in range(1, 201)]
    if [r["id"] for r in rows] != expected:
        raise ValueError("unexpected FIX-001 historical family order")
    docs = [{k: row[k] for k in FIELDS} for row in rows]
    if len({"".join(r["text"].split()) for r in docs}) != len(docs):
        raise ValueError("duplicate visible article")
    if not all(
        r["text"].strip() and r["questions"] and all(q.strip() for q in r["questions"])
        for r in docs
    ):
        raise ValueError("missing visible input")
    return {"dev48": docs[:48], "review152": docs[48:]}


def register(root, out):
    out.mkdir(parents=True, exist_ok=True)
    config = json.loads((root / "protocol-v2-r1.json").read_bytes())
    expected = config["inputs"]["design.json"]
    protocol = {
        "historical_origin": "V4-FIX-001 natural",
        "input_sha256": expected,
        "input_fields": FIELDS,
        "development": "F001..F048 fixed BT002 development",
        "replication": "F049..F200 census of all remaining families in historical order",
        "exclusions": "none; abort on missing or duplicate normalized text",
        "label_access": False,
        "new_sealed_access": False,
        "independent_confirmatory": False,
        "targets": {"one_of_48": 15, "two_of_48": 8, "operations": 4, "choices": 3},
    }
    lock(out / "preregistration.json", protocol)
    data = (root / "sealed" / "design.json").read_bytes()
    if digest(data) != expected:
        raise ValueError("historical design changed")
    manifest = {}
    for name, docs in panels(json.loads(data)).items():
        manifest[name] = {
            "sha256": lock(out / f"{name}.json", docs),
            "families": len(docs),
            "visible_queries": sum(len(r["questions"]) for r in docs),
            "topics": dict(Counter(r["sector"] for r in docs)),
        }
    lock(out / "visible-manifest.json", manifest)
    print(manifest)


if __name__ == "__main__":
    register(*map(Path, sys.argv[1:]))
