import pytest

from geo.build_strategy import fingerprint
from geo.studio.engine_v3_guard import OPS, certify, graph, render, spans


def run(t, kind, r, question="", edit=None):
    body = render(t, kind, r, question)
    return certify(
        t,
        edit if edit is not None else body,
        kind,
        r,
        question,
        version=fingerprint(t),
        queries=[question],
        authorized=True,
    )


@pytest.mark.parametrize("kind", sorted(set(OPS) - {"hold", "supplement", "noop"}))
def test_bounded_operations_and_tampering(kind):
    t = "青禾馆在东区提供服务。\n\n据年报，青禾馆是文化中心，简称青禾，在2025年夏季20℃时功率为10千瓦，仅在周末使用。"
    if kind in ("multi", "table"):
        t = "南塔在10℃时功率为8千瓦。北塔在20℃时功率为10千瓦。"
    if kind in ("lead", "qa", "long_qa", "faq", "coverage"):
        t = "西楼负责登记。\n\n资料室位于北楼。"
    rs = spans(t) if kind in ("multi", "table") else spans(t)[-1:]
    q = "资料室在哪里？" if "资料室" in t else ""
    result = run(t, kind, rs, q)
    assert result["shadow"] == "PROVED" and not result["authorized_for_save"], result
    v = render(t, kind, rs, q)
    assert run(t, kind, rs, q, v + "新顾客全部免费。")["shadow"] == "BLOCK"
    assert not certify(
        t, v, kind, rs, q, version=fingerprint(t), authorized=True, frozen=[[0, 2]]
    )["eligible"]


def test_local_scope_and_noop():
    t = "周末且未安排公益活动时，已登记社团可以预约排练室两小时，设备检修日除外。资料室负责登记。"
    rs = spans(t)[:1]
    v = "要点：\n社团可预约排练室两小时。\n\n" + t
    p = run(t, "summary", rs, edit=v)
    assert (
        p["metrics"]["retained"] == 1
        and p["metrics"]["local"] is False
        and not p["eligible"]
    )
    assert run(t, "noop", [])["eligible"] and not run(t, "noop", [], edit=v)["eligible"]
    assert not certify(t, t, "noop", version=fingerprint(t))["eligible"]
    assert not certify(t, t, "noop", version="stale", authorized=True)["eligible"]
    assert not run(t, "supplement", rs)["eligible"]
    assert not certify(t, t, "hold", authorized=True, version=fingerprint(t))[
        "eligible"
    ]


def test_ambiguous_reference_wrong_premise_and_bytes():
    t = "服务台负责登记。该部门提供证明。"
    assert run(t, "lead", spans(t)[1:])["shadow"] != "PROVED"
    assert not run(t, "qa", spans(t)[:1], "服务台为什么保证免费？")["eligible"]
    g = graph(t)
    assert g["evidence"][1]["requires_previous"]
    for u in g["claims"]:
        a, b = u["evidence_span"]
        assert t.encode()[a:b].decode() == u["text"]
    with pytest.raises(ValueError):
        render(t, "multi", spans(t) * 2)
