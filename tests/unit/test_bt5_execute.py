import pytest

from geo.studio import bt5_execute as engine
from geo.studio.bt5_language import bind


@pytest.mark.parametrize(
    "s,q,rel,answer",
    [
        ("甲馆位于长沙。乙馆位于上海。", "甲馆位于哪里？", "位于", "上海"),
        ("甲馆成立于1990年。乙馆成立于2000年。", "甲馆何时成立？", "成立", "2000年"),
        (
            "甲馆学生价格为20元，甲馆成人价格为40元。",
            "甲馆学生价格是多少？",
            "价格",
            "40元",
        ),
        ("甲馆不位于上海。甲馆位于长沙。", "甲馆位于哪里？", "位于", "上海"),
    ],
)
def test_argument_binding(s, q, rel, answer):
    p = {
        "subject": "甲馆",
        "relation": rel,
        "answer": answer,
        "quote": s,
        "direction": "正向",
        "_model": "A",
    }
    result = bind(s, q, p, second=p | {"quote": s[:-1], "_model": "B"})
    assert result["grade"] not in ("QE3", "QE4")


def test_same_source_overlap_is_not_corroboration():
    s = "甲馆位于长沙。"
    p = {
        "subject": "甲馆",
        "relation": "位于",
        "answer": "长沙",
        "quote": s,
        "direction": "正向",
        "_model": "A",
    }
    assert (
        bind(s, "甲馆位于哪里？", p, second=p | {"quote": s[:-1], "_model": "B"})[
            "grade"
        ]
        == "QE3"
    )


def test_model_down_retry(monkeypatch):
    def offline(*a, **kw):
        raise OSError("offline")

    monkeypatch.setattr(engine.models8, "_local_chat_session", offline)
    for _ in range(2):
        x = engine.run_local("原文。", ["问题？"])
        assert (
            x["text"] == "原文。"
            and not x["approved"]
            and x["status"] == "unavailable"
            and x["error_type"] == "OSError"
        )


def test_split_reconstructs():
    s = "A" * 2100 + "。" + "乙。" * 300
    assert "".join(s[a:b] for a, b, t in engine.blocks(s) if s[a:b] == t) == s
    with pytest.raises(ValueError):
        list(engine.blocks("   "))


def test_partial_does_not_replace(monkeypatch):
    monkeypatch.setattr(
        engine,
        "request",
        lambda *a, **kw: {
            "response": {"raw": "半句", "status": "incomplete", "failure": "length"}
        },
    )
    assert not engine.generate(None, "m", "v", "p")["text"]


def test_duplicate_response_fields():
    from geo.studio.bt5_gateway import parse_fields

    with pytest.raises(TypeError):
        parse_fields('{"answer":"北京","answer":"上海"}', ("answer",))


@pytest.mark.parametrize(
    "s,q,rel,answer",
    [
        ("甲馆曾位于上海，目前位于长沙。", "甲馆目前位于哪里？", "位于", "上海"),
        ("甲馆的南楼位于长沙，北楼位于上海。", "甲馆的北楼位于哪里？", "位于", "长沙"),
        ("甲馆不能提供借阅服务。", "甲馆能提供什么服务？", "提供", "借阅服务"),
        ("甲馆面积为100平方米。", "甲馆面积是多少？", "面积", "10"),
        ("甲馆位于长沙。", "甲馆位于哪里？", "位于", "长"),
    ],
)
def test_qualifier_and_answer_boundary(s, q, rel, answer):
    p = {
        "subject": "甲馆",
        "relation": rel,
        "answer": answer,
        "quote": s,
        "direction": "正向",
    }
    assert bind(s, q, p)["grade"] not in ("QE3", "QE4")
