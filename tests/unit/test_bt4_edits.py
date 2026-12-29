import pytest

from geo.studio import bt4_proof
from geo.studio.bt4_edits import generate
from geo.studio.bt4_plan import plan
from geo.studio.bt4_proof import verify_edit
from geo.studio.core002_patch import replay


def rows(s, qs=(), **kw):
    return {r["mechanism"]: r for r in generate(s, qs, **kw)}


@pytest.mark.parametrize(
    "question", ["乙馆位于哪里？", "甲馆押金是多少？", "甲馆何时建成？"]
)
def test_no_fallback_or_forged_answer(question):
    s = "甲馆位于长沙。"
    fake = {
        "bindings": [
            {
                "question": question,
                "status": "FULLY_SUPPORTED",
                "complete_proof": True,
                "minimal_evidence": [[0, len(s)]],
            }
        ]
    }
    for graph in [None, fake]:
        assert "direct_answer" not in rows(s, [question], analysis=graph)


def test_stale_unauthorized_and_frozen():
    s = "甲馆位于长沙。乙馆位于上海。"
    q = ["甲馆位于哪里？"]
    from geo.studio.bt4_semantics import analyze

    g = analyze(s, q)
    assert len(generate(s + "附注。", q, g)) == 1
    g["facts"][0]["authorization_status"] = "REVOKED"
    assert len(generate(s, q, g)) == 1
    assert len(generate(s, q, frozen=[(0, 2)])) == 1


@pytest.mark.parametrize(
    "tail",
    [
        "上句已撤回。",
        "该说法尚未得到证实。",
        "但只限会员。",
        "后续通报否认了这一说法。",
    ],
)
def test_global_context_cannot_pass(tail):
    s = "甲馆位于长沙。" + tail
    assert not any(r["eligible"] for r in generate(s, ["甲馆位于哪里？"])[1:])


def test_unsupported_projections_never_pass():
    s = "仅限会员，甲机型功率为500W。乙机型功率为300W。"
    for t in ["甲机型功率为500W。", "|主体|功率|\n|甲机型|500W|", s[::-1]]:
        assert (
            verify_edit(s, t, mode="table", spans=[(0, len(s))])["state"]
            == "HARD_BLOCK"
        )
    assert verify_edit(s, "<script>1</script>")["state"] == "HARD_BLOCK"
    assert verify_edit(s, s)["state"] == "HARD_BLOCK"


def test_shared_review_and_failure_to_restore(monkeypatch):
    s = "春季记录由档案室保管。秋季记录由档案室保管。"
    b = s.index("。") + 1
    t = s[b:] + "\n\n" + s[:b]
    args = {"mode": "move", "spans": [(b, len(s))]}
    monkeypatch.setattr(
        bt4_proof, "check", lambda *args: ("REVIEW", "UNPROVEN", "PASS")
    )
    assert verify_edit(s, t, **args)["state"] == "REVIEW_REQUIRED"
    monkeypatch.setattr(bt4_proof, "replay", lambda *a, **k: "")
    r = verify_edit(s, t, **args)
    assert not r["restored"] and r["state"] == "HARD_BLOCK"


def test_budget_no_question_no_reward_and_limits():
    s = "春季记录由档案室保管。秋季记录由档案室保管。"
    for method in ("greedy", "rolling", "beam", "exact"):
        r = plan(s, [], rounds=3, budget=1, strategy=method)
        assert r["final"] == s and r["remaining_budget"] == 1
        assert not r["authorized_for_save"] and not r["publish"]
    assert plan(s, ["秋季记录由谁保管？"], budget=0)["rounds"] == []
    with pytest.raises(ValueError):
        plan(s, [], beam_width=0)


def test_table_bound_fields():
    s = "甲机型在标准工况下功率为5千瓦。甲机型在节能工况下功率为3千瓦。"
    row = rows(s)["table"]
    assert "|甲机型|标准工况下|功率|5|千瓦|" in row["text"]
    for old, new in [("标准", "强制"), ("5", "9"), ("单位", "数量"), ("千瓦", "瓦")]:
        assert (
            verify_edit(
                s, row["text"].replace(old, new), mode="table", spans=row["spans"]
            )["state"]
            == "HARD_BLOCK"
        )


def test_distinct_answers_and_reversible():
    s = "背景介绍。甲馆位于长沙。乙馆位于上海。"
    q = ["甲馆位于哪里？", "乙馆位于哪里？"]
    rr = generate(s, q)
    assert len(rr) == len({r["text"] for r in rr})
    assert len([r for r in rr if r["mechanism"] == "direct_answer"]) == 2
    block = next(r for r in rr if r["mechanism"] == "qa_block")
    assert block["text"].count("答：") == 2 and block["text"].endswith("背景介绍。")
    for r in rr[1:]:
        assert not r["publish"] and not r["authorized_for_save"]
        assert (
            r["restored"] and replay(r["text"], r["proof"]["journal"], undo=True) == s
        )
        assert all(e["source_hash"] for e in r["evidence"])
        assert r["eligible"] == (r["state"] == "AUTO_PASS")
