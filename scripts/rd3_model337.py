"""Run local editors on source-bound slots, then independent serial NLI and whole-text gates."""

import argparse
import json
from contextlib import ExitStack
from pathlib import Path
from threading import Event
from time import monotonic

from geo.build_verify.nli import OfflineNLI
from geo.build_verify.semantic_edit import fresh_prose
from geo.experiments.rd3_baselines import instruction, parse
from geo.studio import models8
from geo.studio.core_rewrite import OUTPUT_MARKUP, protected_text
from geo.studio.rd3_editor import packet
from geo.studio.rd3_evidence import analyze
from scripts.autonomous_models192 import SECOND_MODEL, SECOND_PIN
from scripts.rd2_audit225 import fingerprint, read, store
from scripts.rd3_runner import code_hash, execute, file_hash


def verify_reply(text, p, raw, nli):
    try:
        proposed = parse(raw, p)
    except (ValueError, TypeError, RecursionError):
        return {"status": "CONTRACT_REJECT"}
    start, end = p["source_spans"][0]
    buf = text.encode()
    if buf[start:end].decode() != p["source"]:
        raise ValueError("Stale packet")
    a, b = len(buf[:start].decode()), len(buf[:end].decode())
    new = proposed["proposed_text"]
    if new == p["source"]:
        return {"status": "UNCHANGED", "proposal": proposed}
    if len(new) > max(360, len(p["source"]) * 2) or OUTPUT_MARKUP.search(new):
        return {"status": "OUTSIDE_CONTRACT", "proposal": proposed}
    candidate = text[:a] + new + text[b:]
    review = fresh_prose(
        text, candidate, new, a, b, queries=[p["question"]], independent_nli=nli
    )
    changed = protected_text(new) != protected_text(p["source"])
    return {
        "status": "LOCK_CHANGED" if changed else review["status"],
        "proposal": proposed,
        "text": candidate,
        "review": review,
        "patch": {"before": text[a:b], "after": new, "start": a, "end": b},
        "authorized_for_save": False,
    }


def call(client, prompt, limit):
    start = monotonic()
    first = None
    pieces = []
    finish = None
    usage = None
    with client.stream(
        "POST",
        "/v1/chat/completions",
        json={
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "seed": 31337,
            "max_tokens": limit,
            "stream": True,
            "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"enable_thinking": False},
        },
        timeout=140,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                continue
            obj = json.loads(line[5:])
            if obj.get("usage"):
                usage = obj["usage"]
            for c in obj.get("choices", []):
                content = c.get("delta", {}).get("content")
                if content:
                    if first is None:
                        first = monotonic() - start
                    pieces.append(content)
                if c.get("finish_reason"):
                    finish = c["finish_reason"]
    return {
        "raw": "".join(pieces),
        "elapsed": monotonic() - start,
        "first": first,
        "usage": usage,
        "finish": finish,
        "prompt_hash": fingerprint(prompt),
    }


def main(root, nli_folder, weights):
    protocol = root / "protocols/RD3-P1"
    files = read(protocol / "model_manifest.json")
    if (
        file_hash(nli_folder / "model.onnx") != files["nli"]
        or file_hash(nli_folder / "tokenizer.json") != files["nli_tokens"]
        or file_hash(nli_folder / "config.json") != files["nli_config"]
    ):
        raise ValueError("NLI mismatch")
    nli = OfflineNLI(nli_folder, batch_size=1)
    corpus = root / "BUILD-317/corpus-local.json"
    if file_hash(corpus) != read(protocol / "dataset_manifest.json")["source"]:
        raise ValueError("Corpus differs")
    docs = {r["family"]: r for r in read(corpus)}
    jobs = []
    for key in read(protocol / "split_manifest.json")["panel"]:
        doc = docs[key]
        article = doc["text"]
        a = analyze(article, doc["queries"][0])
        bound = packet(article, a)
        for arm in ("A1", "A2", "A3", "A5"):
            jobs.append(
                {"family": key, "arm": arm, "source": doc["source"], "packet": bound}
            )
    out = root / "BUILD-337"
    out.mkdir(exist_ok=True)
    store(out / "assignment-local.json", jobs)
    version = code_hash(
        [
            Path(__file__).resolve().relative_to(Path.cwd()),
            Path("src/geo/studio/rd3_editor.py"),
            Path("src/geo/studio/rd3_evidence.py"),
            Path("src/geo/experiments/rd3_baselines.py"),
            Path("scripts/rd3_runner.py"),
            *sorted(Path("src/geo/build_verify").glob("*.py")),
        ]
    )
    for model, artifact in (
        ("qwen3_8b", None),
        ("qwen25_15b", models8.LocalChatArtifact(weights, SECOND_PIN, SECOND_MODEL)),
    ):
        with ExitStack() as stack:
            session = None

            def run(job, model=model, artifact=artifact, stack=stack):
                nonlocal session
                p = job["packet"]
                if p is None:
                    return {"status": "NO_SLOT", "model": model}
                if session is None:
                    session = stack.enter_context(
                        models8._local_chat_session(
                            monotonic() + 3600,
                            Event(),
                            context_size=4096,
                            artifact=artifact,
                        )
                    )
                client, backend = session
                if backend["version"] != files[model]:
                    raise ValueError("Wrong generator")
                raw = call(client, instruction(job["arm"], p), 720)
                outcome = (
                    verify_reply(docs[job["family"]]["text"], p, raw["raw"], nli)
                    if raw["finish"] == "stop"
                    else {"status": "INCOMPLETE"}
                )
                print(model, job["arm"], outcome["status"], flush=True)
                return {**raw, **outcome, "backend": dict(backend), "model": model}

            execute(
                out / model,
                jobs,
                {
                    "code": version,
                    "model": files[model],
                    "nli": nli.inference_contract,
                    "protocol": code_hash(sorted(protocol.glob("*"))),
                },
                run,
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("root", "nli", "weights"):
        p.add_argument(arg, type=Path)
    a = p.parse_args()
    main(a.root, a.nli, a.weights)
