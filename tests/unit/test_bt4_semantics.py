import pytest

from geo.studio.bt4_semantics import analyze, verify_edit

CASES = [
    (
        "甲馆位于长沙。",
        "甲馆位于长沙。",
        "乙馆位于哪里？",
        "extract",
        "SUBJECT_MISMATCH",
    ),
    (
        "甲套餐月费为100元。",
        "甲套餐月费为100元。",
        "甲套餐押金是多少？",
        "extract",
        "ATTRIBUTE_MISMATCH",
    ),
    (
        "标准套餐免运费。配送时间为三天。但该优惠仅限新用户。",
        "标准套餐免运费。",
        None,
        "summary",
        "CONDITION_OR_POLARITY_LOST",
    ),
    ("甲套餐100元，乙套餐200元。", "甲套餐100元。", None, "rewrite", "FACT_DELETED"),
    (
        "甲套餐仅限学生，乙套餐仅限教师。",
        "甲套餐仅限教师，乙套餐仅限学生。",
        None,
        "rewrite",
        "CONDITION_OR_POLARITY_LOST",
    ),
    (
        "仅限会员，甲机型功率为500W。",
        "|机型|功率|\n|---|---|\n|甲机型|500W|",
        None,
        "table",
        "TABLE_CONDITION_OMITTED",
    ),
]


@pytest.mark.parametrize("source,candidate,question,mode,needle", CASES)
def test_bt004_known_vulnerabilities(source, candidate, question, mode, needle):
    result = verify_edit(source, candidate, question=question, mode=mode)
    assert result["state"] == "HARD_BLOCK" and needle in result["reasons"]


def binding(source, q):
    result = analyze(source, [q])
    row = result["bindings"][0]
    assert set(row["evidence_ids"]) <= {f["fact_id"] for f in result["facts"]}
    return row


@pytest.mark.parametrize(
    "source,q",
    [
        ("云河馆位于长沙。", "云桥馆位于哪里？"),
        ("甲套餐月费为100元。", "甲套餐押金是多少？"),
        ("甲机型功率为100瓦。", "甲机型重量是多少？"),
        ("云河馆位于长沙。", "云河馆为什么免票？"),
        ("云河馆位于长沙。", "在哪里？"),
        ("云河馆位于长沙。", "云河馆位于哪里，何时成立？"),
        ("云河馆位于长沙。", "云河馆和云山馆位于哪里？"),
        ("云河馆位于长沙。", "云河馆位于北京吗？"),
        ("云河馆成立于1900年。", "云河馆为什么成立？"),
        ("夏季课程提供面授。", "夏季课程适合哪些人？"),
        ("夏季课程费用为100元。", "夏季课程退款规则是什么？"),
        ("夏季课程费用为100元。", "夏季课程是否保证结果？"),
        ("甲套餐历史价格为100元。", "甲套餐目前价格是多少？"),
        ("甲套餐价格为100元。价格已撤销。", "甲套餐价格是多少？"),
        ("云河馆位于长沙。", "云河馆在哪个省份？"),
        ("云河馆位于长沙。云山馆位于深圳。该馆仅限会员。", "云河馆位于哪里？"),
        ("暴雨导致积水。", "暴雨的原因是什么？"),
    ],
)
def test_no_incomplete_pass(source, q):
    assert binding(source, q)["status"] != "FULLY_SUPPORTED"


@pytest.mark.parametrize(
    "source,q,expected",
    [
        ("甲馆位于长沙。", "甲馆位于哪里？", 1),
        ("乙馆位于苏州。", "乙馆在哪裡？", 1),
        ("甲套餐月费为100元。", "甲套餐月费是多少？", 1),
        ("甲套餐押金为100元。", "甲套餐押金是多少？", 1),
        ("甲馆位于长沙。甲馆成立于1900年。", "甲馆位于哪里，何时成立？", 2),
        ("甲馆位于长沙。甲馆位于长沙。", "甲馆位于哪里？", 1),
        ("暴雨导致积水。", "积水的原因是什么？", 1),
        ("甲馆位于长沙。", "哪家馆位于长沙？", 1),
        (
            "|机型|功率|\n|---|---|\n|甲机型|500W|\n表注：仅限会员。",
            "甲机型功率是多少？",
            3,
        ),
    ],
)
def test_proof(source, q, expected):
    row = binding(source, q)
    assert row["status"] == "FULLY_SUPPORTED", row
    assert row["query"]["required_facts"]
    assert len(row["minimal_evidence"]) == len(row["removal_checks"]) == expected
    assert all(
        c["necessary"] and not c["still_supported"] for c in row["removal_checks"]
    )


@pytest.mark.parametrize("dist", [1, 2, 3, 5, 10, 20])
def test_dependency(dist):
    source = "标准套餐免运费。\n\n" + "配送信息。\n\n" * (dist - 1)
    row = binding(source + "但该优惠仅限新用户。", "标准套餐免运费吗？")
    assert row["status"] == "FULLY_SUPPORTED" and len(row["minimal_evidence"]) == 2
    assert len(row["evidence_ids"]) == 2 and row["context_dependency"]
    assert (
        binding(source + "该优惠已撤销。", "标准套餐免运费吗？")["status"]
        != "FULLY_SUPPORTED"
    )


def test_conflict():
    row = binding("甲馆位于长沙。甲馆位于南京。", "甲馆位于哪里？")
    assert row["status"] == "CONFLICTING_EVIDENCE" and len(row["evidence_ids"]) == 2


def test_frozen_never_claims_full_support():
    row = analyze("甲馆位于长沙。", ["甲馆位于哪里？"], frozen=["sealed"])["bindings"][
        0
    ]
    assert row["status"] == "REVIEW_REQUIRED" and not row["complete_proof"]


def test_unknown_insert():
    assert verify_edit("今天晴。", "今天晴。稳赚十倍。")["state"] != "AUTO_PASS"
    assert (
        verify_edit("甲馆位于长沙。", "甲馆位于长沙。保证回报。")["state"]
        != "AUTO_PASS"
    )


def test_valid_extract():
    assert (
        verify_edit(
            "甲馆位于长沙。乙馆位于苏州。",
            "甲馆位于长沙。",
            question="甲馆位于哪里？",
            mode="extract",
        )["state"]
        == "AUTO_PASS"
    )


@pytest.mark.parametrize(
    "source,q",
    [
        ("北城馆位于北京。该馆成立于1980年。", "北城馆何时成立？"),
        ("北城馆位于北京。东城馆位于南京。前者成立于1980年。", "北城馆何时成立？"),
        ("# 甲机型\n- 功率为500W。", "甲机型功率是多少？"),
        ("星河研究院简称星院。星院位于北京。", "星河研究院位于哪里？"),
    ],
)
def test_two_span_chains(source, q):
    row = binding(source, q)
    assert row["status"] == "FULLY_SUPPORTED" and len(row["removal_checks"]) == 2


@pytest.mark.parametrize(
    "source,q,state",
    [
        ("甲馆位于长沙。", "甲馆位于北京吗？", "FALSE_PREMISE"),
        ("套餐月费为100元。", "套餐月费和押金是多少？", "PARTIALLY_SUPPORTED"),
        ("甲馆位于长沙。", "甲馆位于哪里，何时成立？", "PARTIALLY_SUPPORTED"),
        ("甲馆位于长沙。", "请生成文章", "OUT_OF_SCOPE"),
        ("甲馆位于长沙。", "在哪里？", "AMBIGUOUS"),
    ],
)
def test_statuses(source, q, state):
    assert binding(source, q)["status"] == state
