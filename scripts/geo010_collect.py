"""010A local intervention. Reuse the exact R1 gateway and sealed request cache."""

import argparse
import os
import time
from pathlib import Path

from scripts import geo009_run as old
from scripts.geo001_recount import verify_inputs

OUT = old.OUT.parent / "core-research010a"
PANEL = Path(os.environ.get("GEO009_PANEL", ""))
BASE = Path(os.environ.get("GEO009_WORK", ""))
WORK = BASE.parent / "geo010a"


def marked(q, parts):
    old.require(
        list(parts) == [str(i + 1) for i in range(len(parts))] and 1 <= len(parts) <= 5,
        "source numbering",
    )
    return old.spec_for(q, {"【来源" + i + "】": v for i, v in parts.items()})


def plan():
    old.require(
        BASE.is_absolute()
        and BASE.name == "geo009r1"
        and not BASE.is_symlink()
        and WORK.resolve() == BASE.resolve().parent / "geo010a"
        and not WORK.is_symlink()
        and not WORK.resolve().is_relative_to(old.ROOT),
        "location",
    )
    old.require(
        old.read(BASE / "frozen.json") == old.lock() == old.read(old.OUT / "lock.json"),
        "009 drift",
    )
    panel = {d["id"]: d["questions"] for d in verify_inputs(PANEL)}
    source = old.read(BASE / "main-jobs.json")
    old.require(
        len(source) == 20
        and [j["family"] for j in source] == ["R090"] * 12 + ["R035"] * 8,
        "cohort",
    )
    jobs = []
    for j in source:
        old.require(j["q"] in (1, 2) and len(panel[j["family"]]) == 2, "question")
        q = panel[j["family"]][j["q"] - 1]
        prompt, spec = old.spec_for(q, j["parts"])
        old.require(
            j["prompt"] == prompt
            and j["spec"] == spec
            and old.fingerprint(spec) == j["key"],
            "baseline identity",
        )
        r = old.validate_cached(old.read(BASE / "answers" / (j["key"] + ".json")), spec)
        old.require(r["status"] == "complete", "unpaired baseline")
        prompt, spec = marked(q, j["parts"])
        jobs.append(j | {"prompt": prompt, "spec": spec, "key": old.fingerprint(spec)})
    old.require(len({j["key"] for j in jobs + source}) == 40, "collision")
    return jobs


def freeze(jobs):
    files = [
        "scripts/geo010_collect.py",
        "scripts/geo009_run.py",
        "research/review/core-research010a/protocol.md",
        "research/results/core-research009/ledger.csv",
    ]
    pin = {
        "cap": 20,
        "files": {
            n: list(
                old.hashlib.sha256(
                    (old.ROOT / n).read_bytes().replace(b"\r\n", b"\n")
                ).digest()
            )
            for n in files
        },
    }
    old.seal(OUT / "lock.json", pin)
    WORK.mkdir(exist_ok=True)
    old.seal(WORK / "binding.json", {"lock": pin, "requests": [j["key"] for j in jobs]})


def run():
    jobs = plan()
    old.require(
        (OUT / "lock.json").is_file() and (WORK / "binding.json").is_file(),
        "freeze first",
    )
    freeze(jobs)
    old.require(
        old.prepare(PANEL, BASE, "main") == old.read(BASE / "main-jobs.json"),
        "input drift",
    )
    from geo.studio import models8

    for stage, batch in (("probe", jobs[:12]), ("all", jobs)):
        dest = WORK / (stage + "-done.json")
        if not dest.exists():
            old.space(WORK)
            for _ in range(36):
                if (
                    models8._memory()["available_mib"] >= 1152
                    and models8._gpus()[0]["free_mib"] >= 5900
                ):
                    break
                time.sleep(5)
            old.collect(WORK, stage, batch, Path(os.environ["GEO009_MODEL"]))
        receipt = old.read(dest)
        old.require(
            receipt["complete"] == receipt["seen"] == len(batch)
            and min(receipt["after"]) > 5 * 2**30,
            "incomplete stage",
        )
        print(stage, receipt["seen"], receipt["seconds"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["freeze", "run"])
    if p.parse_args().mode == "freeze":
        freeze(plan())
    else:
        run()
