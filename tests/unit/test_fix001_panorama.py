import json

import pytest

from geo.build_strategy import fingerprint
from scripts.fix001_panorama import by_char, html, replay, variants
from scripts.fix001_panorama_review import ARMS, balanced, cards, tags


def test_display_allocation_is_fixed_by_design_order_and_topic():
    docs = [{"id": str(i), "sector": i % 5} for i in range(70)]
    assert balanced(docs, 4) == [str(i) for i in range(20)]
    with pytest.raises(ValueError):
        balanced(docs[:9], 2)


def test_display_negative_transfer_and_no_gold():
    v = {"B0": "甲", "B8": "乙"}
    r = {
        "versions": v,
        "preview": {"candidates": [{"qualification": {"level": 2}, "text": "丙"}]},
    }
    scores = [
        {"role": i, "arm": arm, "adopted": int(i == int(arm == "B8"))}
        for i in range(2)
        for arm in ARMS
    ]
    states = tags(r, scores)
    assert {
        "跨问题负迁移",
        "修复版退化",
        "修复版改善",
        "普通 GEO 优于修复版",
        "待人工复核",
    } <= set(states)
    assert "已证实安全误拒" not in states and "已证实事实错误" not in states
    for bad in [scores[1:], scores + scores[:1], []]:
        with pytest.raises(ValueError):
            tags(r, bad)


def test_source_evidence_is_character_bound_and_safe_to_embed():
    t = "🌟 小镇在海边。\n\n峰高为590米。"
    found = by_char(t)
    assert len(found) >= 2
    for f in found:
        assert t[slice(*f["range"])] == f["text"]
        assert t.encode()[slice(*f["span"])].decode() == f["text"]
    value = {"title": "</script><script>throw 1</script>&"}
    p = html(value)
    assert value["title"] not in p
    assert json.loads(p.split('id="payload">')[1].split("</script>")[0]) == value
    assert "default-src 'none'" in p


def test_same_text_cannot_inherit_permissions():
    d = {"text": "正文", "questions": ["问题"]}
    q = {
        "candidate_sha256": fingerprint("正文"),
        "source_sha256": fingerprint("正文"),
        "level": 3,
        "save": False,
        "publish": False,
        "export": False,
    }
    noop = {"text": "正文", "id": "noop", "eligible": True, "qualification": q}
    other = noop | {"id": "other", "eligible": False, "qualification": q | {"level": 1}}
    r = {
        "versions": dict.fromkeys(ARMS, "正文"),
        "decisions": {"B8": "noop"},
        "preview": {
            "original": "正文",
            "questions": ["问题"],
            "candidates": [noop, other],
        },
    }
    assert variants(r, d)[2] == "noop"
    with pytest.raises(ValueError, match="unqualified"):
        variants(r | {"decisions": {"B8": "other"}}, d)
    r["versions"]["candidate:other"] = "正文"
    with pytest.raises(ValueError, match="invalid candidate"):
        variants(r, d)


def test_answer_position_cannot_be_dropped_or_duplicated(tmp_path):
    d = {"sector": "测试", "id": "T", "text": "原文"}
    for answers in ([], [{"family": "T", "arm": "B0", "role": 0}] * 2):
        with pytest.raises(ValueError, match="duplicated"):
            replay(tmp_path, d, [d], {"B0": "原文"}, [{}], answers, "model")


def test_review_reuses_only_bound_receipts_and_never_grants_approval(
    tmp_path, monkeypatch
):
    from scripts import fix001_panorama_review as module

    def stub(client, msg, paired):
        value = "同等" if paired else "良好"
        return {
            "raw": json.dumps(dict.fromkeys(("fact", "style"), value)),
            "finish": "stop",
        }

    monkeypatch.setattr(module, "ask", stub)
    args = ("原稿内容。", "原稿内容。", ["这是原稿吗？"], tmp_path, "test")
    card = cards(*args, client=lambda: (None, {"version": "test"}))
    assert cards(*args) == card
    assert len(card["requests"]) == 4 and len(set(card["requests"])) == 2
    assert (
        not card["authorized_for_save"]
        and not card["approval"]
        and not card["production_training"]
    )
    assert json.loads(json.dumps(card)) == card
    with pytest.raises(ValueError, match="missing machine"):
        cards(*args[:-1], "different")
    first = next((tmp_path / "review-cache").glob("*.json"))
    v = json.loads(first.read_text(encoding="utf8"))
    first.write_text(json.dumps(v | {"prompt": "tampered"}), encoding="utf8")
    with pytest.raises(ValueError, match="binding drift"):
        cards(*args)
