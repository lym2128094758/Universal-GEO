"""Private natural-case illustration. CPU-only, two local Qwen requests per pair."""

import json
import os
import random
import sys
import time
from pathlib import Path
from threading import Event
from unittest.mock import patch

from geo.build_verify.nli import OfflineNLI
from geo.studio import models8
from geo.studio.engine_v4_local import invoke_local
from geo.studio.engine_v4_review import VERSION, digest, review_pair
from scripts.rd3_runner import file_hash, freeze


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def panel(root):
    keys = [f"N{i:03}" for i in range(1, 37)]
    lock = read(root / "selection-lock.json")
    for key in keys:
        f = root / "chosen" / (key + ".json")
        if file_hash(f) != lock[key]:
            raise ValueError("unsealed decision")
        yield key, read(f)


def run(root, output):
    nli = OfflineNLI(
        Path.home() / ".cache/universal-geo/nli-mdeberta-b5113eb", batch_size=8
    )
    small = models8.LocalChatArtifact(
        Path(os.environ["GEO_MVP_SMALL_MODEL"]),
        "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",  # pragma: allowlist secret - public model digest
        "Qwen2.5 1.5B Q4_K_M",
    )
    rng = random.Random(42113)
    deadline = time.monotonic() + 7200
    dest = output / "private-ratings"
    stop = Event()
    with (
        patch.object(models8, "_device", return_value="CPU"),
        models8._local_chat_session(
            deadline, stop, context_size=4096, artifact=small
        ) as (client, backend),
    ):
        if backend["device_requested"] != "CPU":
            raise RuntimeError("CPU required")
        for key, result in panel(root):
            t = result["versions"]["NO_OP"]
            qs = result["preview"]["questions"]
            for arm in ("rawGEO", "rawE06"):
                if (output / "STOP").exists():
                    return
                flip = bool(rng.randrange(2))
                v = result["versions"][arm]
                bound = digest([t, v, qs])
                name = key + "-" + arm + ".json"
                if (dest / name).exists():
                    prior = read(dest / name)
                    if (
                        prior["review"]["binding"] != bound
                        or prior["review"]["version"] != VERSION
                        or prior["flip"] != flip
                        or prior["model"] != backend["version"]
                        or prior["semantic"] != nli.inference_contract
                    ):
                        raise ValueError("unbound review")
                    continue
                receipts = []

                def invoke(role, prompt, receipts=receipts):
                    answer = invoke_local(client, role, prompt)
                    receipts.append({"role": role, "prompt": prompt, **answer})
                    return answer["answer"]

                invoke.family = "Qwen"
                before = dict(nli.stats)
                review = review_pair(
                    t, v, qs, invoke=invoke, entail=nli.infer_many, flip=flip
                )
                assert (
                    review["binding"] == bound
                    and len(receipts) == 2
                    and not review["approval"]
                )
                freeze(
                    dest,
                    {
                        name: {
                            "model": backend["version"],
                            "device": backend["device_requested"],
                            "semantic": nli.inference_contract,
                            "flip": flip,
                            "review": review,
                            "receipts": receipts,
                            "changed": t != v,
                            "nli": {
                                k: nli.stats[k] - before.get(k, 0)
                                for k in ("pairs", "tokens", "seconds")
                            },
                        }
                    },
                )
                print(key, arm, review["status"], flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
