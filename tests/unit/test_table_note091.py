"""Check candidate bytes and source binding independently of OP_04C."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from test_build_strategy import example

from geo.build_strategy import execute, fingerprint
from geo.build_verify import verify
from geo.verification.independent_shadow import Evidence


def test_verify_independently_binds_the_structured_note_to_one_authorized_row():
    base = example("OP_04C")
    original = base["text"]
    raw = base["facts"][0]["quote"]
    candidate = execute("OP_04C", base)["text"]
    at = datetime(2026, 12, 26, tzinfo=UTC)
    evidence = Evidence(raw.encode(), "合成工况文件", True, at - timedelta(days=1))
    start = original.index(base["target"])
    end = start + len(base["target"])
    patch = {
        "start": start,
        "end": end,
        "before": original[start:end],
        "after": original[start:end] + "\n\n注：" + raw,
    }
    options = {
        "as_of": at,
        "authorized": [evidence],
        "source_sha256": fingerprint(original),
        "patches": [patch],
        "parameter_note_binding": ("青松", "人数"),
    }
    outcome = verify(original, candidate, **options)
    proof = outcome["parameter_note"]
    assert outcome["status"] == outcome["rule_status"] == "PASS"
    assert outcome["patch_status"] == "MATCH"
    assert outcome["candidate_sha256"] == fingerprint(candidate)
    assert not outcome["publication_eligible"]
    left, right = proof["original_row"]
    assert original[left:right] == "| 青松 | 10人 |"
    left, right = proof["candidate_note"]
    assert candidate[left:right] == "注：" + raw
    assert proof["evidence_reference"] == "合成工况文件"
    for changed in (
        {"parameter_note_binding": None},
        {"parameter_note_binding": ("青松人", "数")},
        {"parameter_note_binding": ("金杉", "人数")},
        {"authorized": []},
        {"authorized": [replace(evidence, approved=False)]},
        {"authorized": [replace(evidence, valid_until=at)]},
        {"authorized": [replace(evidence, valid_from=at + timedelta(seconds=1))]},
        {"authorized": [evidence, replace(evidence, reference="另一份证据")]},
        {"source_sha256": fingerprint("早期草案")},
        {"patches": []},
        {"frozen": [[start, end]]},
    ):
        refused = verify(original, candidate, **(options | changed))
        assert refused["status"] != "PASS", changed
        assert "parameter_note" not in refused

    modified = candidate.replace("仅限白天", "仅限夜间")
    changed_patch = patch | {"after": patch["after"].replace("仅限白天", "仅限夜间")}
    refused = verify(original, modified, **(options | {"patches": [changed_patch]}))
    assert refused["status"] != "PASS" and "parameter_note" not in refused

    false_quote = raw.replace("10人", "19人")
    false_patch = patch | {"after": patch["after"].replace(raw, false_quote)}
    rejected = verify(
        original,
        candidate.replace(raw, false_quote),
        **(
            options
            | {
                "patches": [false_patch],
                "authorized": [replace(evidence, data=false_quote.encode())],
            }
        ),
    )
    assert rejected["status"] != "PASS" and "parameter_note" not in rejected
