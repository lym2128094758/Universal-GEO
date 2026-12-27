from collections import Counter

from scripts.rd4_challenge501 import mask, semantic, variant


def test_equal_length_placebo():
    q = "何时完成了复核？"
    assert Counter(mask(q, 17)) == Counter(q)
    assert mask(q, 17) != q and len(mask(q)) == len(q)
    t = "甲组复核。"
    v = "\n\n问：" + q + "\n答：" + t + "\n\n"
    x = {"text": v, "patch": {"start": 0, "end": len(t), "before": t, "after": v}}
    assert variant(t, x, q, mask(q)).endswith(t + "\n\n")


def test_group_semantic_neighbors_only():
    class Fixture:
        def embed_texts(self, t):
            return [[1.0, 0.0], [1.0, 0.0], [0.0, 1.0]]

    chunks, s = semantic("甲。乙。丙。", Fixture())
    assert list(chunks.values()) == ["甲。乙。", "丙。"]
    assert s == [1.0, 0.0]
