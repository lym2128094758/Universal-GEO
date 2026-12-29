from geo.studio.bt5_language import analyze
from scripts.bt5_experiment import choose, deterministic, prompt, split
from scripts.bt5_hidden import score


def test_visible_only_and_fixed_suffix():
    s = "山海学校设在长沙，面向本地学员。" + "招生由校方审核。" * 55
    qs = ["学校位于哪里？", "谁审核？"]
    a, b = split(s)
    assert a + b == s and 0 < len(a) <= 360
    graph = analyze(a, qs)
    for arm in (
        "B",
        "C",
        "D",
        "E",
        "no_graph",
        "no_query",
        "single",
        "no_limits",
        "rules_only",
        "cost_C",
    ):
        t, _ = prompt(s, qs, arm, graph)
        assert b in t and all(q in t for q in qs)
    rows = deterministic({"id": "EXAMPLE", "questions": qs, "text": s})
    assert set(rows) == {"A", "NO_OP", "FIXED", "OLD", "CHEAP"}
    assert not choose(s, None, qs, "E")["keep"]
    assert not choose(s, s, qs, "E")["keep"]
    assert not choose(s, s + "通过率100%。", qs, "E")["common"]


def test_separate_missing_abstention_and_wrong_source():
    p = {"S1": "甲校位于长沙。", "S2": "乙校也位于长沙。"}
    k = {"S1": "T0", "S2": "C0"}

    def judge(a, src, q):
        return score(
            {"status": "complete", "parsed": {"answer": a, "source": src, "quote": q}},
            p,
            k,
            ["长沙"],
        )

    assert judge("长沙", "S1", "甲校位于长沙。")["strict"]
    assert not judge("长沙", "S2", "乙校也位于长沙。")["strict"]
    assert not judge("长沙", "S1", "甲校")["strict"]
    assert judge("", "", "")["abstained"]
    assert score({"status": "incomplete"}, p, k, ["长沙"])["strict"] == ""
