"""Replay recorded synthetic model responses through the adapter and verifier."""

import argparse
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from geo.build_strategy import adapt_response, execute, model_request
from geo.build_verify import verify
from geo.infrastructure.llm.adapter import LLMResponse
from scripts.constrained46_probe import MODEL, trials


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def replay(bundle):
    counts = Counter()
    for i, (case, stored) in enumerate(
        zip(trials(), bundle["observations"], strict=True), 1
    ):
        op, variant, fixture = case
        check(
            (op, variant) == (stored["operation"], stored["variant"]), "case mismatch"
        )
        try:
            request = model_request(
                op, fixture, trace_id=UUID(int=i), model=MODEL, max_tokens=160
            )
        except ValueError as exc:
            check(
                variant == "unrelated_query"
                and str(exc) == stored["preflight"] == "QUERY_MISMATCH"
                and stored["model_called"] is False,
                "preflight mismatch",
            )
            counts["preflight_no_call"] += 1
            continue
        check(
            variant == "fixture_query"
            and [m.model_dump() for m in request.messages] == stored["prompt"]
            and fixture == stored["fixture"],
            "stored inputs differ",
        )
        response = LLMResponse.model_validate(stored["response"])
        check(
            response.is_mock is False
            and response.finish_reason == "stop"
            and response.model_snapshot_id == bundle["profile"]["version"]
            and stored["http"] == 200
            and stored["model_called"] is True,
            "incomplete local call record",
        )
        counts["completed_model_calls"] += 1
        try:
            adapted = adapt_response(request, response)
        except ValueError as exc:
            check(
                stored["adapter"] == str(exc) == "UNSAFE_OUTPUT"
                and json.loads(response.text) == {},
                "decision differs",
            )
            counts["empty_response"] += 1
            continue
        check(stored["adapter"] == "MATCH", "adapter mismatch")
        counts["exact_response"] += 1
        candidate = execute(op, fixture | adapted)
        check(
            candidate["changed"] and candidate["publish"] == "HOLD_PUBLISH",
            "operation mismatch",
        )
        edits = [
            {"start": a, "end": b, "before": fixture["text"][a:b], "after": v}
            for a, b, v in candidate["details"]["edits"]
        ]
        audit = verify(
            fixture["text"],
            candidate["text"],
            frozen=fixture["frozen"],
            source_sha256=fixture["version"],
            authorized=[x["value"] for x in fixture.get("facts", [])],
            patches=edits,
            as_of=datetime(2026, 12, 25, tzinfo=UTC),
        )
        check(
            audit["status"] == stored["verification"]
            and [x["code"] for x in audit["findings"]] == stored["findings"],
            "independent verification mismatch",
        )
        counts[audit["status"]] += 1
    return dict(counts)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("bundle", type=Path)
    args = cli.parse_args()
    print(
        json.dumps(replay(json.loads(args.bundle.read_text(encoding="utf8"))), indent=2)
    )


if __name__ == "__main__":
    main()
