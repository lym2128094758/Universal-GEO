"""Resource checkpoint when the twelve preselected pilots have no runnable slot."""

import os
import time
from pathlib import Path

from geo.studio import models8
from scripts.geo009_run import OUT, collect, lock, prepare, read, require, seal, space


def run():
    work = Path(os.environ["GEO009_WORK"])
    panel = Path(os.environ["GEO009_PANEL"])
    weights = Path(os.environ["GEO009_MODEL"])
    require(
        read(OUT / "lock.json") == lock() == read(work / "frozen.json"), "rule drift"
    )
    require(
        read(work / "pilot-jobs.json") == []
        and read(work / "pilot-done.json")["seen"] == 0,
        "not an empty pilot",
    )
    jobs = prepare(panel, work, "main")
    require(jobs and len(jobs) <= 108 * 16, "main batch")
    first = [j for j in jobs if j["family"] == jobs[0]["family"]]
    require(jobs[: len(first)] == first and len(first) <= 16, "first runnable family")
    for stage, batch in [("resource", first), ("continuation", jobs)]:
        path = work / (stage + "-done.json")
        if stage == "continuation":
            prior = read(work / "resource-done.json")
            require(
                prior["inspected"]
                and prior["complete"] > 0
                and prior["seen"] == len({r["key"] for r in first})
                and prior["seconds"] > 0
                and min(prior["after"]) > 5 * 2**30,
                "resource preflight",
            )
        if not path.exists():
            space(work)
            for _ in range(36):
                if (
                    models8._memory()["available_mib"] >= 1152
                    and models8._gpus()[0]["free_mib"] >= 5900
                ):
                    break
                time.sleep(5)
            collect(work, stage, batch, weights)
        proof = read(path)
        require(proof["seen"] == len({r["key"] for r in batch}), "run drift")
        print(stage, proof["seen"], proof["complete"], proof["seconds"], flush=True)
    seal(
        work / "resource-checked.json",
        {"family": first[0]["family"], "pilot_slots": 0, "main_slots": len(jobs)},
    )


if __name__ == "__main__":
    run()
