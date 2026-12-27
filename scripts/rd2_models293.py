"""Cross-check paired frozen edits with a second local generator and serial NLI."""

import argparse
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from threading import Event
from time import monotonic

from geo.studio import models8
from scripts.autonomous_models192 import SECOND_MODEL, SECOND_PIN
from scripts.geo_research_runner import run_items, store
from scripts.rd2_model251 import OfflineNLI, evaluate, fingerprint, message, read


def main(root, nli_path, weights):
    out = root / "BUILD-293"
    out.mkdir(exist_ok=True)
    tasks = read(root / "BUILD-251/assignment-private-local.json")
    docs = {
        r["family"]: r["research_text"]
        for r in read(
            root.parent
            / "GEO-AUTONOMOUS-RD-001/BUILD-187/natural-corpus-private-local.json"
        )
    }
    old = read(root / "BUILD-251/ledger.json")["jobs"]
    nli = OfflineNLI(nli_path, batch_size=1)
    with ExitStack() as stack:
        session = None

        def replay(job):
            nonlocal session
            i = job["i"]
            task = job["task"]
            doc = docs[task["family"]]
            a, b = task["span"]
            prompt = message(task, doc[a:b])
            if (
                fingerprint(doc) != task["source"]
                or fingerprint(prompt) != task["prompt_digest"]
            ):
                raise ValueError("Input mismatch")
            original = old[f"{i:05}"]["result"]
            if (
                original["arm"] != task["arm"]
                or original["backend"]["version"] != models8.QWEN_PIN
            ):
                raise ValueError("Broken baseline")
            if session is None:
                artifact = models8.LocalChatArtifact(weights, SECOND_PIN, SECOND_MODEL)
                session = stack.enter_context(
                    models8._local_chat_session(
                        monotonic() + 1800,
                        Event(),
                        context_size=4096,
                        artifact=artifact,
                    )
                )
            client, backend = session
            start = monotonic()
            res = client.post(
                "/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0,
                    "seed": 9149,
                    "max_tokens": 580,
                    "stream": False,
                },
                timeout=100,
            )
            res.raise_for_status()
            payload = res.json()
            elapsed = monotonic() - start
            choice = payload["choices"][0]
            raw = choice["message"]["content"]
            base = evaluate(task, doc, original["raw"], nli)
            alternate = (
                evaluate(task, doc, raw, nli)
                if choice["finish_reason"] == "stop"
                else {"status": "INCOMPLETE"}
            )
            print(i, base["status"], alternate["status"], flush=True)
            return {
                "arm": task["arm"],
                "base_serial": base,
                "second": alternate,
                "original_status": original["status"],
                "elapsed": elapsed,
                "usage": payload["usage"],
                "raw": raw,
                "backend": backend,
            }

        ledger = run_items(
            [{"i": i, "task": t} for i, t in enumerate(tasks)],
            out,
            {"model": SECOND_PIN, "nli": nli.version, "batch": 1, "seed": 9149},
            replay,
        )
    rows = [x["result"] for x in ledger["jobs"].values() if x["status"] == "COMPLETED"]
    if len(rows) != 18:
        raise ValueError("Incomplete replay")
    result = {
        "baseline_changed": sum(
            r["base_serial"]["status"] != r["original_status"] for r in rows
        )
    }
    for arm in ("A1", "A2", "A4"):
        group = [r for r in rows if r["arm"] == arm]
        result[arm] = {
            k: dict(Counter(r[k]["status"] for r in group))
            for k in ("base_serial", "second")
        } | {
            "tokens_second": sum(r["usage"]["total_tokens"] for r in group),
            "seconds_second": round(sum(r["elapsed"] for r in group), 3),
        }
    store(out / "aggregate.json", result)
    print(result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("root", "nli", "weights"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    main(args.root, args.nli, args.weights)
