"""Recheck the paired evidence prompts without running Qwen or using a database."""

import argparse
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from geo.build_strategy import adapt_response, execute, model_request
from geo.build_verify import verify
from geo.infrastructure.llm.adapter import LLMResponse
from scripts.constrained46_probe import MODEL, trials
from scripts.verify_constrained46 import check


def classify(row, request, fixture, model_id):
    response = LLMResponse.model_validate(row["response"])
    check(
        row["model_called"]
        and row["http"] == 200
        and not response.is_mock
        and response.finish_reason == "stop"
        and response.model_snapshot_id == model_id,
        "invalid local model record",
    )
    try:
        prepared = adapt_response(request, response)
    except ValueError as exc:
        check(str(exc) == row["adapter"] == "UNSAFE_OUTPUT", "adapter decision differs")
        parsed = json.loads(response.text)
        if parsed == {}:
            return ["empty_response"]
        option = json.loads(request.messages[1].content)["option"]
        check(
            set(parsed) == set(option) | {"authorized_fixture_evidence"}
            and all(parsed[k] == v for k, v in option.items()),
            "unexpected response modification",
        )
        return ["extra_field"]
    check(row["adapter"] == "MATCH", "adapter result differs")
    result = execute(request.prompt_template_version.split("/")[-1], fixture | prepared)
    check(
        result["changed"] and result["publish"] == "HOLD_PUBLISH", "candidate differs"
    )
    audit = verify(
        fixture["text"],
        result["text"],
        frozen=fixture["frozen"],
        source_sha256=fixture["version"],
        authorized=[f["value"] for f in fixture.get("facts", [])],
        patches=[
            {"start": a, "end": b, "before": fixture["text"][a:b], "after": v}
            for a, b, v in result["details"]["edits"]
        ],
        as_of=datetime(2026, 12, 25, tzinfo=UTC),
    )
    check(
        audit["status"] == row["verification"]
        and [r["code"] for r in audit["findings"]] == row["findings"],
        "verifier output differs",
    )
    return ["exact_response", audit["status"]]


def replay(baseline, evidence):
    model_id = baseline["profile"]["version"]
    check(evidence["model"]["version"] == model_id, "model versions differ")
    fixtures = {key: f for key, variant, f in trials() if variant == "fixture_query"}
    old = {r["operation"]: r for r in baseline["observations"] if r["model_called"]}
    new = {r["operation"]: r for r in evidence["observations"]}
    check(
        len(old) == len(new) == len(evidence["observations"]) == 12
        and old.keys() == new.keys() == fixtures.keys(),
        "operation inventory differs",
    )
    counts = {"baseline": Counter(), "evidence": Counter()}
    paired = []
    for op, first in old.items():
        second = new[op]
        fixture = fixtures[op]
        trace = LLMResponse.model_validate(first["response"]).trace_id
        request = model_request(
            op, fixture, trace_id=trace, model=MODEL, max_tokens=160
        )
        old_messages = [m.model_dump() for m in request.messages]
        check(
            first["prompt"] == old_messages and first["fixture"] == fixture,
            "baseline inputs differ",
        )
        old_user = json.loads(old_messages[1]["content"])
        fact_ids = set(old_user["option"]["fact_ids"])
        if not second["paired"]:
            check(
                not fact_ids and second["reason"] == "NO_FACT_IDS",
                "unexpected exclusion",
            )
            continue
        new_user = json.loads(second["prompt"][1]["content"])
        provided = new_user.pop("authorized_fixture_evidence")
        check(
            second["fixture"] == fixture
            and second["prompt"][0] == old_messages[0]
            and new_user == old_user
            and len(provided) == len(fact_ids)
            and {f["fact_id"] for f in provided} == fact_ids,
            "paired prompts differ beyond supplied evidence",
        )
        expected = {f["fact_id"]: f for f in fixture.get("facts", [])}
        check(
            all(
                all(
                    k in expected[f["fact_id"]] and expected[f["fact_id"]][k] == v
                    for k, v in f.items()
                )
                for f in provided
            ),
            "evidence values differ",
        )
        for label, row in (("baseline", first), ("evidence", second)):
            counts[label].update(classify(row, request, fixture, model_id))
        paired.append(op)
    return {
        "paired_operations": paired,
        "excluded_no_fact": len(fixtures) - len(paired),
        "counts": counts,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("baseline", type=Path)
    cli.add_argument("evidence", type=Path)
    args = cli.parse_args()
    print(
        json.dumps(
            replay(
                *[
                    json.loads(p.read_text(encoding="utf8"))
                    for p in (args.baseline, args.evidence)
                ]
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
