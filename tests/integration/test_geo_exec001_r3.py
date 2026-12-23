"""Real isolated WP10–WP13 regression for disputed availability claims."""

from dataclasses import replace

import pytest
from test_geo_exec001_pipeline import actor, decision, execute, setup
from test_geo_exec001_r2 import CLAIM, SOURCE

from geo.document_processing.exec001_claim_context import ClaimStatus
from geo.generation import exec001_source

_ = actor

NOTICES = (
    "本季课表中已撤下这三项安排。",
    "教师示范、分组演练与课后作业点评均已成为历史。",
    "本学期的课程仅剩自习，以上三项均已从课表中移除。",
    "更正：本学期柏盏夜校只提供场地，不提供任何教学服务。",
    "柏盏夜校原有的三项教学服务仅限上学期，本学期一项也没有。",
)


@pytest.mark.parametrize("number", range(len(NOTICES)))
def test_r3_disputed_claim_never_reaches_an_edit_slot(wp04, actor, number):
    source = _source(number)
    run = f"r3-block-{number}"
    project, headers, article = setup(wp04, actor, run, source)
    report, _ = decision(wp04, run, project, headers, article)
    assert report["action"] == "NO_OP"
    assert "EXEC001_SAFE_UNIQUE_SOURCE_BINDING_REQUIRED" in str(
        report["rejection_reasons"]
    )


def _source(number):
    return (
        SOURCE.read_text(encoding="utf-8")
        .strip()
        .replace(CLAIM, f"{CLAIM}\n\n{NOTICES[number]}", 1)
    )


@pytest.mark.parametrize("number", range(len(NOTICES)))
def test_r3_wp13_survives_failed_generation_and_patch_replay(
    wp04, actor, monkeypatch, number
):
    classify = exec001_source.classify

    def broken(*args, **kwargs):
        return replace(
            classify(*args, **kwargs),
            claim_status=ClaimStatus.CURRENT,
            contradicting_evidence=(),
        )

    monkeypatch.setattr(exec001_source, "classify", broken)
    run = f"r3-fault-{number}"
    project, headers, article = setup(wp04, actor, run, _source(number))
    report, _ = decision(wp04, run, project, headers, article)
    result = execute(wp04, run, report, headers)["wp13"]
    assert result["deterministic_status"] == "BLOCKED"
    assert not result["publication_eligible"]
    assert "WP13_EXEC001_SOURCE_PROOF_INVALID" not in result["violation_codes"]
