"""Commit candidates before opening any evaluation labels."""

import argparse
from pathlib import Path

from geo.studio.core002_patch import facts
from scripts.core002_pool import build
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze


def lock(root):
    docs = read(root / "data/design.json")
    files = {}
    for doc in docs:
        name = doc["id"] + ".json"
        gen = root / "generation" / name
        freeze(root / "inventory", {name: facts(doc["text"])})
        pool = build(doc, read(gen))
        freeze(root / "pool", {name: pool})
        files[name] = [file_hash(gen), file_hash(root / "pool" / name)]
        print(name, pool["choices"]["conservative"], flush=True)
    freeze(root / "pool", {"sealed.json": files})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    lock(p.parse_args().root)
