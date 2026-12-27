"""Paired local re-generation with immutable text anchors and independent model checks."""

import argparse
import json
from collections import Counter
from pathlib import Path
from threading import Event
from time import monotonic

import httpx

from geo.application.content_errors import ContentError
from geo.build_verify.nli import OfflineNLI
from geo.studio import core_rewrite, models8
from scripts.run_pipeline099 import write


def checkpoint(path, payload):
    pending = path.with_suffix(".pending")
    write(pending, payload)
    pending.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--excerpt", type=Path, required=True)
    parser.add_argument("--full", type=Path, required=True)
    parser.add_argument("--nli", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--aggregate", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = []
    for fmt, path in (("text", args.excerpt), ("markdown", args.full)):
        for case in json.loads(path.read_text(encoding="utf8")):
            previous = case["arms"]["E"]
            if previous.get("model_calls") and case["semantic_plan"]["picked"]:
                manifest.append((fmt, case))
    path = args.out / "anchored-rewrite-private-local.json"
    done = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    nli = OfflineNLI(args.nli, batch_size=2) if args.nli else None
    with models8._local_chat_session(
        monotonic() + 1500, Event(), context_size=4096
    ) as (model, backend):
        for fmt, case in manifest:
            key = case["case_id"]
            if key in done and done[key]["new"]["status"] != "MODEL_ERROR_RETRY":
                continue
            before = case["arms"]["E"]
            result = None
            for _ in range(2):
                try:
                    result = core_rewrite.execute(
                        case["source"],
                        fmt,
                        [case["query"]],
                        [],
                        case["semantic_plan"],
                        local_model=model,
                        backend=backend,
                        contract=core_rewrite.ANCHORED_CONTRACT,
                        independent_nli=nli,
                    )
                    break
                except (httpx.HTTPError, ContentError, ValueError, KeyError) as error:
                    result = {
                        "status": "MODEL_ERROR_RETRY",
                        "candidate": None,
                        "error": type(error).__name__,
                    }
            done[key] = {
                "previous": before["status"],
                "previous_had_candidate": bool(before["candidate"]),
                "new": result,
                "family": case["family"],
                "fmt": fmt,
            }
            checkpoint(path, done)
            print(key, result["status"], flush=True)
    required = {row["case_id"] for _, row in manifest}
    if required != done.keys():
        raise ValueError("incomplete or mismatched anchored sample ledger")
    summary = {
        "historical_development_cases": len(done),
        "used_independent_nli": nli is not None,
        "paired_new_verdict": dict(
            Counter(f"{r['previous']}/{r['new']['status']}" for r in done.values())
        ),
        "new_text_candidates": sum(
            bool(r["new"].get("candidate")) for r in done.values()
        ),
        "new_candidates_pending_review": sum(
            r["new"]["status"] == "REVIEW_REQUIRED" for r in done.values()
        ),
        "nli_directional_rows": sum(
            bool((r["new"].get("adjudication") or {}).get("independent_nli"))
            for r in done.values()
        ),
        "approved_semantic_retained": 0,
    }
    checkpoint(args.out / "aggregate.json", summary)
    if args.aggregate:
        write(args.aggregate, summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
