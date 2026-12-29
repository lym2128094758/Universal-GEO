import pytest

from geo.build_strategy import fingerprint
from geo.studio.bt4_review import packet, parse, prepare


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "  ",
        "{bad",
        '{"text":"a","text":"b"}',
        '{"text":"a","approved":true}',
        "[]",
        "\x00",
        "x" * 60001,
    ],
)
def test_reject_ambiguous_returns(raw):
    with pytest.raises(ValueError):
        parse(raw)


def test_preserve_leading_lines_and_fenced_markdown():
    assert parse("\n\n甲馆。") == "\n\n甲馆。"
    assert parse("```markdown\n## 标题\n甲馆。\n```") == "## 标题\n甲馆。"
    assert parse('{"text":"蓝色"}') == "蓝色"


def test_ungranted_and_frozen_cannot_export_or_write():
    s = "青云馆位于长沙。隐蔽区不外发。"
    p = {
        "retained": s,
        "source": fingerprint(s),
        "queries": ["青云馆在哪里？"],
        "actions": [{"span": [0, 8]}],
        "state": "OPEN",
        "reasons": [],
        "format": "markdown",
        "external": False,
        "frozen": [],
    }
    with pytest.raises(PermissionError):
        packet(p)
    with pytest.raises(PermissionError):
        prepare(p, {"action": "semantic_save", "raw": "新增内容", "origin": "web"})
    p["external"] = True
    assert "隐蔽区" not in packet(p)[1]
    p["frozen"] = [[0, 2]]
    with pytest.raises(PermissionError):
        prepare(p, {"action": "semantic"})
