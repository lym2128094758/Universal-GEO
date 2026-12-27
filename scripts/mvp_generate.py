"""Run the Studio candidate function against a fixed local panel. No evaluation data in prompts."""

import argparse
import time
from pathlib import Path

from geo.build_verify.nli import OfflineNLI
from geo.studio.mvp_drafts import bound_drafts
from geo.studio.rd4_generation import infer
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import code_hash, execute, file_hash, freeze
from scripts.rd4_models441 import serial


def run(root, prior, weights, nli, phase):
    src = root / "inputs" / (phase + ".json")
    rows = read(src)
    dest = root / "safe" / phase
    manifest = read(prior / "protocols/RD4-P1/model_manifest.json")
    for f, k in (
        ("model.onnx", "nli"),
        ("tokenizer.json", "nli_tokens"),
        ("config.json", "nli_config"),
    ):
        if file_hash(nli / f) != manifest[k]:
            raise ValueError("Wrong NLI")
    judge = OfflineNLI(nli)
    code = code_hash(
        [
            Path(__file__),
            Path("src/geo/studio/mvp_drafts.py"),
            Path("src/geo/studio/rd4_generation.py"),
            Path("src/geo/studio/rd4_workbench.py"),
        ]
    )
    freeze(
        dest,
        {
            "setup.json": {
                "ids": [x["family"] for x in rows],
                "hash": file_hash(src),
                "code": code,
            }
        },
    )

    def study(name, client):
        if name == "qwen3_8b" and phase == "batch":
            return
        sign = {"model": manifest[name], "code": code, "nli": judge.inference_contract}
        started = time.monotonic()

        def work(row):
            def invoke(k, prompt, limit):
                def request(item):
                    c, b = client()
                    return infer(c, k, prompt, limit) | {"backend": dict(b)}

                return execute(
                    dest / "requests" / name / row["family"] / k,
                    [{"prompt": prompt, "limit": limit}],
                    sign,
                    request,
                )[0]

            result = bound_drafts(row["text"], row["queries"][:2], invoke, judge)
            print(
                name,
                row["family"],
                result["status"],
                [x["status"] for x in result["drafts"].values()],
                flush=True,
            )
            return result | {"family": row["family"], "model": name}

        result = execute(dest / name, rows, sign, work)
        store(
            dest / (name + "-summary.json"),
            {
                "n": len(result),
                "duration": time.monotonic() - started,
                "planned": sum(bool(x.get("plan")) for x in result),
                "changed": sum(
                    "text" in v for x in result for v in x["drafts"].values()
                ),
            },
        )

    serial(prior, weights, study)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("root", "prior", "weights", "nli"):
        p.add_argument(k, type=Path)
    p.add_argument("phase", choices=["smoke", "batch"])
    a = p.parse_args()
    run(a.root, a.prior, a.weights, a.nli, a.phase)
