from geo.studio.bt2_binding import analyze
from geo.studio.bt2_facts import build
from geo.studio.engine_v3_guard import spans


def result(t, q, authorized=True):
    return analyze(
        t, [q], build(t, "demo", authorized_spans=spans(t) if authorized else ())
    )[0]


def test_exact_question_and_grant():
    t = "夏湾门票价格为80元。"
    q = "夏湾门票价格是多少元？"
    assert result(t, q)["status"] == "complete"
    assert result(t, q, False)["status"] == "authorization_required"
    assert result(t, "秋湾门票价格是多少元？")["status"] != "complete"
    assert result(t, "夏湾门票价格是多少万元？")["status"] != "complete"


def test_status_not_false_certainty():
    t = "展馆门票价格为80元。展馆门票价格为30元。"
    assert result(t, "展馆门票价格是多少元？")["status"] == "conflict"
    assert result("海面平静。", "收费步骤？")["status"] == "unanswerable"
    assert not result("展馆价格为80元，仅限老人。", "展馆价格是多少元？")[
        "complete_proof"
    ]
