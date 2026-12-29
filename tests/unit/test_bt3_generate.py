from geo.studio.bt3_generate import catalog, render
from geo.studio.bt3_registry import reading
from geo.studio.engine_v3_guard import spans
from scripts.bt3_open import assess


def test_open_reply_has_no_delivery_permission():
    source = "北城是一座古城。"
    for raw in ('{"text":"北城是一座古城。"}', '{"text":"南城是一座古城。"}', "x"):
        assert not assess(source, ["北城是什么？"], len(source), raw, "stop")[
            "recommend"
        ]


def test_reject_fragments_as_subjects():
    for s in [
        "青山剧团作为文化组织参加。",
        "总面积通常为十亩。",
        "上述为旧址。",
        "示例中白江学院简称云书院。",
    ]:
        assert reading(s) is None


def test_bounded_compression_and_multisentence():
    t = "北城是一座古城。南城是著名港口。申请人数不少于50人。"
    edits = catalog(t, ["北城、南城有什么区别？"], spans(t))
    assert any(e["mode"] == "summary" and t[:16] in render(t, e) for e in edits)
    assert any("至少50人" in render(t, e) for e in edits)
    assert not catalog(t, ["北城是什么？"], [])
