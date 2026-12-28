import pytest

from geo.build_strategy import fingerprint
from geo.studio.engine_v3_guard import certify, render
from geo.studio.engine_v3_lab import (
    compile_v2,
    diagnose,
    experiment,
    registry,
    slices,
    validate,
)
from scripts.engine_v3_cases import examples, make
from scripts.engine_v3_planning import compare, planning
from scripts.rd4_matrix421 import split


@pytest.fixture
def article():
    _, _, t, q = list(examples())[16]
    return make(17, t, q)


def test_identity_and_counts(article):
    c, _ = registry()
    assert (
        len(c) == 18
        and len({v["operation_id"] for x in c.values() for v in x["atoms"]}) == 62
    )
    assert len(diagnose(article)["cards"]) == 18
    assert "R3.qa" in c[3]["research"] and "OP_03B" not in c[3]["research"]
    assert slices(article["retained"]) == split(article["retained"])


@pytest.mark.parametrize(
    "ids",
    [
        [18, 2],
        [4, 6],
        [1, 1],
        [True],
        [3, 12],
        [10, 9],
        [13],
        [16],
        [17],
        [14, 4],
        [],
        [1, 2, 5, 8],
    ],
)
def test_reject(ids):
    with pytest.raises(ValueError):
        validate(ids)


def test_fail_closed(article):
    for p in (article | {"frozen": [[0, 2]]}, article | {"reasons": ["暂停"]}):
        assert not experiment(p, [1])["rows"]
    for p in (article | {"state": "REVOKED"}, article | {"source": "other"}):
        with pytest.raises(PermissionError):
            experiment(p, [6])
    with pytest.raises(ValueError):
        experiment(article, [1], width=100)
    assert experiment(article, [18])["chosen"] == article["retained"]


def test_prompt_boundary(article):
    slots = [article["actions"][0]["slot"]]
    for style in ("修复", "逐轮", "整篇", "分段", "单项"):
        r = compile_v2(article, [1, 6], slots, style)
        assert "事实白名单" in r["instruction"] and r["example"][0]["slot"] == slots[0]
        assert article["retained"] not in r["instruction"]
    with pytest.raises(PermissionError):
        compile_v2(article | {"external": False}, [1], slots)
    with pytest.raises(ValueError):
        compile_v2(article, [1], ["other"])


def test_numeric_binding_is_exact():
    t = "设备校准。蓝山泵在标准模式下运行20分钟。每周复检。"
    r = [(t.index("蓝"), t.index("每"))]
    body = render(t, "bind_block", r)
    for after in [
        body.replace("20", "30"),
        body.replace("标准", "夜间"),
        body.replace("分钟", "小时"),
        body + "续保。",
    ]:
        assert not certify(
            t, after, "bind_block", r, authorized=True, version=fingerprint(t)
        )["eligible"]


def test_combo(article):
    t = article["retained"]
    q = article["queries"]
    paths, choices = compare(t, q)
    assert any(r[2] == "可比" for r in paths)
    assert len(planning(t, q, choices)) == 8
    z = experiment(article, [], "auto", 2)
    assert len({r["text"] for r in z["rows"]}) == len(z["rows"])
    assert all(not r["gate"]["authorized_for_save"] for r in z["rows"])
