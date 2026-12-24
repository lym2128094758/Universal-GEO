import pytest

from geo.studio.article import analyze
from geo.studio.deep3 import diagnose


def test_citation_alignment_and_frozen_identity():
    text = "甲公司学费为200元[1]。\n\n[1]: 收费公示"
    d = diagnose(text, ["甲公司费用是多少？以及何时入学？"], industry="教育")
    expected = analyze(text, "甲公司费用是多少？以及何时入学？")["features"]

    def stable(fs):
        return {
            k: {a: v for a, v in f.items() if a != "elapsed_ms"} for k, f in fs.items()
        }

    assert stable(d["frozen_features"]) == stable(expected)
    assert len(d["frozen_features"]) == 20 and not d["production"]
    assert [q["status"] for q in d["queries"]] == ["CITED_CANDIDATE", "UNKNOWN"]
    assert d["candidate_features"]["query_coverage"]["value"] == 0.5
    assert d["graph"]["authorization"] == "UNKNOWN"


def test_attribution_and_ambiguous_alias_are_not_evidence():
    d = diagnose(
        "甲公司指出，甲公司学费为200元。",
        ["甲公司学费是多少？", "星光学费是多少？"],
        glossary={"甲公司": ["星光"], "乙公司": ["星光"]},
    )
    assert [q["status"] for q in d["queries"]] == ["TEXT_ONLY", "UNKNOWN"]
    assert d["candidate_features"]["evidence_distance"]["value"] is None
    assert d["candidate_features"]["citation_coverage"]["value"] == 0


def test_conflict_requires_same_entity_metric_and_period():
    d = diagnose("甲公司学费为200元。甲公司学费为300元。乙公司学费为100元。", [])
    assert len(d["conflicts"]) == 1 and d["conflicts"][0]["subject"] == "甲公司"
    assert not diagnose("2021年甲公司学费为200元。2022年甲公司学费为300元。", [])[
        "conflicts"
    ]
    assert not diagnose("甲公司学费为1万元。甲公司学费为10000元。", [])["conflicts"]


def test_identical_lines_and_missing_values():
    s = "这里记录本地服务流程。"
    d = diagnose(s + s + "\n\n" + s, [], fmt="text")
    f = d["candidate_features"]
    assert f["within_repeat"]["value"] == f["cross_repeat"]["value"] == 1
    assert f["query_coverage"]["value"] is None
    assert f["conclusion_position"]["value"] is None
    assert len(f) == 11


@pytest.mark.parametrize("queries", ["abc", [" "], ["a"] * 33, [None], ["a" * 501]])
def test_reject_malformed_input(queries):
    with pytest.raises(ValueError):
        diagnose("甲", queries)


def test_purpose_is_distinct_from_answer_type():
    d = diagnose(
        "服务中心建议准备两份证明材料。",
        ["入学前需要准备什么？", "预约服务怎么样？", "两种产品有哪些区别？"],
    )
    assert [v["purpose"] for v in d["queries"]] == ["howto", "review", "comparison"]
    assert d["queries"][1]["status"] == "UNKNOWN"
