"""Check conservative location relevance without weakening literal grounding."""

import pytest

from geo.build_planning.local_evaluation import LocalEvidence
from geo.build_verify import verify

SOURCE = "青湾服务站接受到场预约。"
QUESTION = "青湾服务站在哪里登记？"
SCOPE = "QUERY_ANSWER_SCOPE_UNPROVEN"


@pytest.mark.parametrize(
    ("answer", "scoped"),
    [
        ("青湾服务站在一层窗口办理登记。", True),
        ("青湾服务站的登记地点为一层窗口。", True),
        ("青湾服务站每周开始办理登记。", False),
        ("青湾服务站在一层窗口办理借阅。", False),
        ("蓝湾服务站在一层窗口办理登记。", False),
        ("青湾服务站在一层窗口办理登记仅供示意。", False),
    ],
)
def test_authorized_literal_answer_must_address_where_for_same_owner_and_action(
    answer, scoped
):
    candidate = SOURCE + "\n\n问：" + QUESTION + "\n答：" + answer
    prior = verify(SOURCE, candidate, authorized=(answer,))
    assert prior["status"] == "PASS"
    report = verify(SOURCE, candidate, queries=(QUESTION,), authorized=(answer,))
    assert report["status"] == ("PASS" if scoped else "REVIEW_REQUIRED")
    assert (SCOPE in {f["code"] for f in report["findings"]}) is not scoped
    assert not report["publication_eligible"]
    if not scoped:
        score = LocalEvidence(SOURCE, (QUESTION,), (answer,)).compare(
            candidate, verdict="PASS"
        )
        assert score["status"] == "QUERY_LEAKAGE" and score["score"] is None


def test_replacing_an_unrelated_answer_is_not_a_preexisting_exception():
    a = "青湾服务站提供图书服务。"
    b = "青湾服务站提供借阅服务。"
    source = SOURCE + "\n\n问：" + QUESTION + "\n答：" + a
    changed = source.replace(a, b)
    assert SCOPE not in {
        i["code"] for i in verify(source, source, queries=[QUESTION])["findings"]
    }
    report = verify(source, changed, authorized=[b], queries=[QUESTION])
    assert report["status"] != "PASS"
    assert SCOPE in {f["code"] for f in report["findings"]}
