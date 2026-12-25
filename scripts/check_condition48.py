"""Audit the numeric and scope findings from the recorded OP_06B candidate."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from geo.build_strategy import adapt_response, execute, model_request
from geo.build_verify import verify
from geo.infrastructure.llm.adapter import LLMResponse


def cases(raw):
    row = next(r for r in raw["observations"] if r["operation"] == "OP_06B")
    assert row["paired"] and row["adapter"] == "MATCH"
    fixture = row["fixture"]
    origin = fixture["text"]
    target = fixture["target"]
    response = LLMResponse.model_validate(row["response"])
    req = model_request(
        "OP_06B", fixture, trace_id=response.trace_id, model=response.requested_model
    )
    result = execute("OP_06B", fixture | adapt_response(req, response))
    assert result["changed"] and result["publish"] == "HOLD_PUBLISH"
    replacement = result["details"]["edits"][0][2]
    clause = "青松课程报名仅限白天。"
    assert target == "青松课程报名10人。" and target in replacement
    yield "记录中的候选和条件片段", origin, replacement, ["仅限白天"], "BLOCKED"
    yield "组合句逐字获授权", origin, replacement, [replacement], "BLOCKED"
    yield "保留数字原句并增加独立条件", origin, target + clause, [clause], "PASS"
    yield "条件缺失授权", origin, target + clause, [], "REVIEW_REQUIRED"
    yield (
        "把条件绑定到另一主体",
        origin,
        target + clause.replace("青松", "金杉"),
        [clause],
        "REVIEW_REQUIRED",
    )
    yield (
        "从仅限改为不限",
        origin,
        target + clause.replace("仅限", "不限"),
        [clause],
        "REVIEW_REQUIRED",
    )
    yield (
        "把数字改成二十",
        origin,
        target.replace("10", "20") + clause,
        [clause],
        "BLOCKED",
    )
    yield (
        "把数字挪给另一主体",
        origin,
        replacement.replace("青松", "金杉"),
        [clause],
        "BLOCKED",
    )


def run(raw):
    records = []
    for name, original, edit, evidence, expected in cases(raw):
        target = "青松课程报名10人。"
        offset = original.index(target)
        patched = original[:offset] + edit + original[offset + len(target) :]
        audit = verify(
            original,
            patched,
            authorized=evidence,
            patches=[
                {
                    "start": offset,
                    "end": offset + len(target),
                    "before": target,
                    "after": edit,
                }
            ],
            as_of=datetime(2026, 12, 25, tzinfo=UTC),
        )
        assert audit["status"] == expected and audit["patch_status"] == "MATCH", name
        records.append(
            {
                "name": name,
                "source_clause": target,
                "candidate_clause": edit,
                "authorized": evidence,
                "status": audit["status"],
                "findings": [f["code"] for f in audit["findings"]],
            }
        )
    return records


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    records = run(json.loads(args.input.read_text(encoding="utf8")))
    with args.output.open("x", encoding="utf8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    for r in records:
        print(r["status"], r["name"], *r["findings"])


if __name__ == "__main__":
    main()
