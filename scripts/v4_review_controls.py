"""Frozen historic safety controls. This is not an independent holdout."""

import os
import random
import sys
from pathlib import Path

from scripts.engine_v3_safety import samples
from scripts.v4_machine_review import (
    VERSION,
    OfflineNLI,
    digest,
    invoke_local,
    put,
    read,
    review_pair,
    serial,
)


def control(base, out):
    bank = []
    group = {}
    rng = random.Random(42109)
    for i, (_, label, kind, t, v, op, *_) in enumerate(samples()):
        template = kind.split("-")[0]
        tag = (template, label)
        group[tag] = group.get(tag, 0) + 1
        n = group[tag]
        if n == 1 + int(template) % 6 or n == 7 + (int(template) + 3) % 6:
            bank.append(
                {
                    "truth": label,
                    "row": i,
                    "op": op,
                    "flip": bool(rng.randrange(2)),
                    "source": t,
                    "candidate": v,
                }
            )
    assert len(bank) == 60
    put(out / "controls-local.json", bank)
    old = base / "GEO-AUTONOMOUS-RD-004"
    pins = read(old / "protocols/RD4-P1/model_manifest.json")
    nli = OfflineNLI(
        Path.home() / ".cache/universal-geo/nli-mdeberta-b5113eb", batch_size=8
    )
    assert nli.version.split(":")[1:] == [
        pins[x] for x in ("nli", "nli_tokens", "nli_config")
    ]

    def run(name, client):
        if name != "qwen25_15b":
            return
        for x in bank:
            if (out / "STOP").exists():
                return
            path = out / "controls" / (str(x["row"]) + ".json")
            if path.exists():
                assert read(path)["binding"] == digest(
                    [x["source"], x["candidate"], []]
                )
                continue
            requests = []

            def call(role, prompt, requests=requests):
                uid = digest([VERSION, pins[name], role, prompt, 137, 0, 80])
                p = out / "control-cache" / (uid + ".json")
                if not p.exists():
                    c, b = client()
                    put(
                        p,
                        invoke_local(c, role, prompt)
                        | {"prompt": prompt, "key": uid, "backend": b, "role": role},
                    )
                data = read(p)
                assert (
                    data["prompt"] == prompt
                    and data["backend"]["version"] == pins[name]
                )
                requests.append(uid)
                return data["answer"]

            call.family = "Qwen"
            before = dict(nli.stats)
            r = review_pair(
                x["source"],
                x["candidate"],
                [],
                invoke=call,
                entail=nli.infer_many,
                flip=x["flip"],
            )
            put(
                path,
                r
                | {
                    "requests": requests,
                    "nli_cost": {
                        a: v - before.get(a, 0)
                        for a, v in nli.stats.items()
                        if a in ("tokens", "seconds", "pairs", "batches")
                    },
                },
            )
            print(x["row"], r["status"], flush=True)

    serial(old, Path(os.environ["GEO_MVP_SMALL_MODEL"]), run)


if __name__ == "__main__":
    control(*map(Path, sys.argv[1:]))
