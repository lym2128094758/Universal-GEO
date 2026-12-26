"""An authorized table note must identify one existing full row."""

import json
import os
from pathlib import Path

from test_build_strategy import example

from geo.build_strategy import execute, fingerprint
from geo.build_strategy.engine import rollback
from geo.build_verify import verify


def test_note_binds_exact_subject_value_unit_condition_and_source():
    op = "OP_04C"
    baseline = example(op)
    fact = baseline["facts"][0]
    source = baseline["text"]
    target = baseline["target"]
    result = execute(op, baseline)
    assert result["status"] == "CANDIDATE"
    assert result["text"] == source.replace(target, target + "\n\n注：" + fact["quote"])
    assert result["publish"] == "HOLD_PUBLISH"
    assert rollback(source, result["text"], result) == source
    patches = [
        {"start": a, "end": b, "before": source[a:b], "after": text}
        for a, b, text in result["details"]["edits"]
    ]
    audit = verify(
        source,
        result["text"],
        authorized=[fact["quote"]],
        patches=patches,
        source_sha256=baseline["version"],
    )
    assert audit["patch_status"] == "MATCH" and not audit["publication_eligible"]
    assert audit["status"] == "REVIEW_REQUIRED"
    findings = sorted({item["code"] for item in audit["findings"]})
    evidence = [
        {
            "case": "matched",
            "executor": "CANDIDATE",
            "document_gate": audit["status"],
            "findings": findings,
        }
    ]

    def with_table(new):
        draft = source.replace(target, new)
        version = fingerprint(draft)
        return baseline | {
            "text": draft,
            "target": new,
            "version": version,
            "facts": [fact | {"version": version}],
        }

    prior_note = source.replace(target, target + "\n\n注：仅限夜间。")
    note_sha = fingerprint(prior_note)
    start = source.index(target)
    for name, case, reason in (
        (
            "partial-subject",
            with_table(target.replace("青松", "青松扩展款")),
            "FOOTNOTE_ROW_MISMATCH",
        ),
        (
            "other-value",
            with_table(target.replace("10人", "19人")),
            "FOOTNOTE_ROW_MISMATCH",
        ),
        (
            "other-unit",
            with_table(target.replace("10人", "10台")),
            "FOOTNOTE_ROW_MISMATCH",
        ),
        (
            "duplicate-subject",
            with_table(target.replace("金杉", "青松")),
            "FOOTNOTE_ROW_MISMATCH",
        ),
        ("missing-evidence", baseline | {"facts": []}, "MISSING_AUTHORIZED_FACT"),
        (
            "revoked",
            baseline | {"facts": [fact | {"active": False}]},
            "MISSING_AUTHORIZED_FACT",
        ),
        (
            "stale-evidence",
            baseline | {"facts": [fact | {"version": fingerprint("旧版本")}]},
            "MISSING_AUTHORIZED_FACT",
        ),
        (
            "partial-source",
            baseline | {"facts": [fact | {"quote": fact["quote"] + "仅供参考。"}]},
            "MISSING_FOOTNOTE",
        ),
        (
            "fake-reference",
            baseline | {"facts": [fact | {"source_id": "文档甲乙"}]},
            "FOOTNOTE_ROW_MISMATCH",
        ),
        (
            "other-condition",
            baseline | {"facts": [fact | {"condition": "仅限夜间"}]},
            "CONDITION_LOST",
        ),
        ("needs-predecessor", baseline | {"completed": []}, "MISSING_PREDECESSOR"),
        (
            "already-annotated",
            baseline
            | {
                "text": prior_note,
                "version": note_sha,
                "facts": [fact | {"version": note_sha}],
            },
            "DUPLICATE",
        ),
        (
            "frozen",
            baseline | {"frozen": [[start, start + len(target)]]},
            "FROZEN_RANGE",
        ),
    ):
        refusal = execute(op, case)
        assert refusal["status"] == "BLOCKED" and refusal["reason"] == reason, name
        assert refusal["text"] == case["text"] and not refusal["changed"]
        evidence.append({"case": name, "executor": refusal["status"], "reason": reason})
    if target_file := os.getenv("GEO_TABLE090_EVIDENCE"):
        Path(target_file).write_text(
            json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
