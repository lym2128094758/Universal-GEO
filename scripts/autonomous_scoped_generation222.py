"""Replay the six frozen families on source-selected paragraphs. Local receipts only."""

import argparse
import json
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from threading import Event
from time import monotonic

import httpx

from geo.build_strategy import fingerprint
from geo.build_verify.nli import OfflineNLI
from geo.studio import core_rewrite, models8
from scripts.autonomous_section_replay221 import read, select
from scripts.geo_research_runner import run_items, store


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("nli", type=Path)
    args = parser.parse_args()
    root = args.root
    out = root / "BUILD-222"
    docs = {
        r["family"]: r["research_text"]
        for r in read(root / "BUILD-187/natural-corpus-private-local.json")
    }
    assignments = read(root / "BUILD-176/assignments-private-local.json")
    tasks = []
    plans = {}
    for row in assignments:
        family, question = row["family"], row["query"]
        doc = docs[family]
        plan = select(doc, question)
        if (
            plan["source_sha256"] != row["source_sha256"]
            or plan["section_status"] != "RESOLVED"
            or not plan["picked"]
        ):
            raise ValueError("Frozen source mismatch or no section-local slot")
        if family in plans:
            raise ValueError("Duplicate family")
        plans[family] = plan
        for contract in (None, core_rewrite.ANCHORED_CONTRACT):
            message = core_rewrite.prompt(doc, [question], plan, contract=contract)
            tasks.append(
                {
                    "family": family,
                    "question": question,
                    "contract": contract,
                    "source": row["source_sha256"],
                    "span": plan["picked"]["editable_scope"],
                    "prompt": fingerprint(message),
                }
            )
    nli = OfflineNLI(args.nli, batch_size=2)
    identity = {
        "experiment": "scoped-generation-v1",
        "generator": models8.QWEN_PIN,
        "nli": nli.version,
        "engine": fingerprint(Path(core_rewrite.__file__).read_text(encoding="utf8")),
    }
    with ExitStack() as stack:
        session = None

        def infer(item):
            nonlocal session
            if session is None:
                session = stack.enter_context(
                    models8._local_chat_session(
                        monotonic() + 1200, Event(), context_size=4096
                    )
                )
            client, backend = session
            family = item["family"]
            try:
                receipt = core_rewrite.execute(
                    docs[family],
                    "markdown",
                    [item["question"]],
                    [],
                    plans[family],
                    local_model=client,
                    backend=backend,
                    contract=item["contract"],
                    independent_nli=nli,
                )
            except httpx.HTTPError as exc:
                raise RuntimeError("Local transport failed") from exc
            if (
                receipt["http"] != 200
                or fingerprint(receipt["prompt"]) != item["prompt"]
                or backend["version"] != identity["generator"]
            ):
                raise ValueError("Model or prompt mismatch, or invalid response")
            print(receipt["status"], flush=True)
            return receipt

        def generate(item):
            try:
                return infer(item)
            except (ValueError, RuntimeError, OSError, KeyError) as error:
                import traceback

                store(
                    out
                    / (
                        "error-"
                        + fingerprint(item["prompt"])[:12]
                        + "-private-local.json"
                    ),
                    {"type": type(error).__name__, "stack": traceback.format_exc()},
                )
                raise

        ledger = run_items(tasks, out / "private-local", identity, generate)
    if any(r["status"] != "COMPLETED" for r in ledger["jobs"].values()):
        raise ValueError("Incomplete, inspect local retry ledger")
    store(out / "tasks-private-local.json", tasks)
    results = {}
    for label, offset in (("R1", 0), ("R2", 1)):
        rows = [
            ledger["jobs"][f"{i:05}"]["result"] for i in range(offset, len(tasks), 2)
        ]
        results[label] = {
            "calls": sum(r["model_calls"] for r in rows),
            "status": dict(Counter(r["status"] for r in rows)),
            "patches": dict(
                Counter(
                    r["adjudication"]["edit_kind"] for r in rows if "adjudication" in r
                )
            ),
            "wp13": dict(
                Counter(
                    r["adjudication"]["wp13"]["status"]
                    for r in rows
                    if "adjudication" in r
                )
            ),
            "nli": dict(
                Counter(
                    r["adjudication"]["stages"]["L3_INDEPENDENT_NLI"]
                    for r in rows
                    if "adjudication" in r
                )
            ),
        }
    results.update(
        families=len(plans), formal_saves=0, human_reviews=0, published_articles=0
    )
    store(out / "aggregate.json", results)
    print(json.dumps(results))


if __name__ == "__main__":
    main()
