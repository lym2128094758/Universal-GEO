"""Local-only bounded clause trial across the six previously assigned paragraphs."""

import argparse
import json
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from threading import Event
from time import monotonic

import httpx

from geo.build_strategy import fingerprint
from geo.build_verify import clause_edit
from geo.build_verify.nli import OfflineNLI
from geo.build_verify.semantic_edit import fresh_prose
from geo.studio import models8
from scripts.autonomous_section_replay221 import read, select
from scripts.geo_research_runner import run_items, store


def decode(raw):
    def unique(pairs):
        if len(pairs) != 1 or pairs[0][0] != "replacement":
            raise ValueError("Invalid response fields")
        return dict(pairs)

    try:
        data = json.loads(raw, object_pairs_hook=unique)
    except (ValueError, TypeError, RecursionError):
        return None
    return data.get("replacement") if isinstance(data, dict) else None


def evaluate(doc, item, raw, nli):
    a, b = item["span"]
    paragraph = doc[a:b]
    if fingerprint(doc) != item["source"]:
        raise ValueError("Document changed")
    kind, patch = clause_edit.assemble(paragraph, item["clause"], decode(raw))
    if patch is None:
        return {"status": kind}
    candidate = doc[:a] + patch + doc[b:]
    review = fresh_prose(
        doc, candidate, patch, a, b, queries=[item["question"]], independent_nli=nli
    )
    return {
        "status": review["status"],
        "replacement_paragraph": patch,
        "adjudication": review,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("nli", type=Path)
    args = parser.parse_args()
    root = args.root
    out = root / "BUILD-223"
    out.mkdir(exist_ok=True)
    docs = {
        r["family"]: r["research_text"]
        for r in read(root / "BUILD-187/natural-corpus-private-local.json")
    }
    assignments = read(root / "BUILD-222/tasks-private-local.json")
    items = []
    for row in assignments:
        if row["contract"] is not None:
            continue
        doc = docs[row["family"]]
        plan = select(doc, row["question"])
        if (
            not plan["picked"]
            or plan["section_status"] != "RESOLVED"
            or plan["source_sha256"] != row["source"]
            or plan["picked"]["editable_scope"] != row["span"]
        ):
            raise ValueError("Frozen paragraph mismatch")
        a, b = row["span"]
        span = clause_edit.locate(doc[a:b])
        items.append(
            {k: row[k] for k in ("source", "family", "question", "span")}
            | {"clause": list(span) if span else None}
        )
    if len(items) != 6 or len({r["family"] for r in items}) != 6:
        raise ValueError("Expected the six paired families")
    nli = OfflineNLI(args.nli, batch_size=2)
    signature = {
        "generator": models8.QWEN_PIN,
        "nli": nli.version,
        "rule": fingerprint(Path(clause_edit.__file__).read_text(encoding="utf8")),
        "runner": fingerprint(Path(__file__).read_text(encoding="utf8")),
    }
    with ExitStack() as stack:
        session = None

        def run(item):
            nonlocal session
            if not item["clause"]:
                return {"status": "NO_SLOT", "model_calls": 0}
            doc = docs[item["family"]]
            a, b = item["span"]
            segment = doc[a:b][slice(*item["clause"])]
            message = clause_edit.instruction(segment)
            if session is None:
                session = stack.enter_context(
                    models8._local_chat_session(
                        monotonic() + 900, Event(), context_size=1024
                    )
                )
            client, backend = session
            if backend["version"] != signature["generator"]:
                raise ValueError("Changed model")
            try:
                response = client.post(
                    "/v1/chat/completions",
                    json={
                        "messages": [{"role": "user", "content": message}],
                        "temperature": 0,
                        "seed": 9149,
                        "max_tokens": 160,
                        "stream": False,
                        "chat_template_kwargs": {"enable_thinking": False},
                    },
                    timeout=85,
                )
                response.raise_for_status()
                choice = response.json()["choices"][0]
            except (httpx.HTTPError, IndexError, TypeError) as error:
                raise RuntimeError("Local generation unavailable") from error
            raw = choice["message"]["content"]
            result = (
                evaluate(doc, item, raw, nli)
                if choice["finish_reason"] == "stop"
                else {"status": "INCOMPLETE"}
            )
            print(result["status"], flush=True)
            return result | {
                "model_calls": 1,
                "fragment": segment,
                "raw": raw,
                "backend": backend,
                "prompt_hash": fingerprint(message),
            }

        ledger = run_items(items, out / "private-local", signature, run)
    if any(j["status"] != "COMPLETED" for j in ledger["jobs"].values()):
        raise ValueError("Inspect and retry incomplete jobs")
    rows = [j["result"] for j in ledger["jobs"].values()]
    reviews = [r["adjudication"] for r in rows if "adjudication" in r]
    summary = {
        "families": len(items),
        "calls": sum(r["model_calls"] for r in rows),
        "statuses": dict(Counter(r["status"] for r in rows)),
        "staged": len(reviews),
        "wp13": dict(Counter(r["wp13"]["status"] for r in reviews)),
        "nli": dict(Counter(r["stages"]["L3_INDEPENDENT_NLI"] for r in reviews)),
        "human_reviews": 0,
        "formal_saves": 0,
        "published_articles": 0,
    }
    store(out / "assignments-private-local.json", items)
    store(out / "aggregate.json", summary)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
