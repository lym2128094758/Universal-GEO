"""Automatic plan, immutable slot verification and serial real model experiments."""

import argparse
from contextlib import ExitStack
from pathlib import Path
from threading import Event
from time import monotonic

from geo.build_verify.nli import OfflineNLI
from geo.studio import models8
from geo.studio.rd4_generation import infer
from geo.studio.rd4_workbench import eligible, experiment
from scripts.autonomous_models192 import SECOND_MODEL, SECOND_PIN
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import code_hash, execute, file_hash


def serial(root, weights, fn):
    files = read(root / "protocols/RD4-P1/model_manifest.json")
    for name, artifact in (
        ("qwen3_8b", None),
        ("qwen25_15b", models8.LocalChatArtifact(weights, SECOND_PIN, SECOND_MODEL)),
    ):
        with ExitStack() as stack:
            session = None

            def client(name=name, artifact=artifact, stack=stack):
                nonlocal session
                if session is None:
                    session = stack.enter_context(
                        models8._local_chat_session(
                            monotonic() + 5400,
                            Event(),
                            context_size=4096,
                            artifact=artifact,
                        )
                    )
                if session[1]["version"] != files[name]:
                    raise ValueError("Wrong model")
                return session

            fn(name, client)


def main(root, nli, weights):
    proto = root / "protocols/RD4-P1"
    out = root / "BUILD-441"
    files = read(proto / "model_manifest.json")
    inputs = root / "BUILD-431/articles-local.json"
    if file_hash(inputs) != read(proto / "dataset_manifest.json")[inputs.name]:
        raise ValueError("Dataset mismatch")
    for key, f in (
        ("nli", "model.onnx"),
        ("nli_tokens", "tokenizer.json"),
        ("nli_config", "config.json"),
    ):
        if file_hash(nli / f) != files[key]:
            raise ValueError("Wrong NLI")
    verifier = OfflineNLI(nli)
    docs = {x["family"]: x for x in read(inputs)}
    panel = read(proto / "split_manifest.json")["panel"]
    jobs = []
    count = 0
    for k in panel:
        doc = docs[k]
        job = eligible(doc["text"], doc["queries"])
        methods = ["plain", "geo", "adapt", "ours", "ours/free"]
        if job["choices"] and count < 2:
            methods.extend(
                "ours/" + str(i) for i in read(proto / "seed_manifest.json")["seeds"]
            )
        count += int(bool(job["choices"]))
        jobs.append({"family": k, "job": job, "methods": methods})
    out.mkdir(exist_ok=True)
    store(out / "assignments-local.json", jobs)
    version = code_hash(
        [
            Path(__file__),
            Path("src/geo/studio/rd4_generation.py"),
            Path("src/geo/studio/rd4_workbench.py"),
            Path("src/geo/studio/rd3_evidence.py"),
            Path("scripts/rd3_runner.py"),
            *sorted(Path("src/geo/build_verify").glob("*.py")),
        ]
    )

    def study(name, client):
        identity = {
            "model": files[name],
            "protocol": code_hash(sorted(proto.glob("*"))),
            "nli": verifier.inference_contract,
            "code": version,
        }

        def work(row):
            k = row["family"]

            def invoke(kind, prompt, limit):
                c, b = client()
                suffix = kind.partition("/")[2]
                seed = int(suffix) if suffix.isdigit() else 137

                def predict(_):
                    result = infer(
                        c,
                        kind,
                        prompt,
                        limit,
                        seed,
                        0.55 if suffix.isdigit() else 0,
                        kind != "ours/free",
                    )
                    return {**result, "backend": dict(b)}

                path = out / "requests" / name / k / kind.replace("/", "-")
                return execute(
                    path,
                    [{"kind": kind, "prompt": prompt, "limit": limit, "seed": seed}],
                    identity,
                    predict,
                )[0]

            result = experiment(
                docs[k]["text"], row["job"], invoke, verifier, row["methods"]
            )
            print(
                name,
                k,
                result["status"],
                [x["status"] for x in result["drafts"].values()],
                flush=True,
            )
            return {"family": k, "model": name, **result}

        execute(out / name, jobs, identity, work)

    serial(root, weights, study)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("root", "nli", "weights"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    main(args.root, args.nli, args.weights)
