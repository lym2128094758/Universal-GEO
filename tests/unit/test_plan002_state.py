import pytest

from geo.decision.plan002_state import Chunk, load_context, net_gain
from geo.verification.plan002_layout import proven_layout


def test_net_gain_cannot_be_accumulated_by_return_to_identical_document():
    base = {"sha256": "original", "query_coverage": 0.7, "context_coverage": 0.5}
    assert net_gain(base, base, (), accepted=True) == 0
    assert (
        net_gain(base, base | {"context_coverage": 1}, [0.01, 0.02], accepted=True)
        == -0.03
    )
    assert (
        net_gain(
            base,
            base | {"sha256": "x", "context_coverage": None},
            [0.01],
            accepted=True,
        )
        is None
    )
    assert net_gain(base, base, [], accepted=False) is None
    with pytest.raises(ValueError):
        net_gain(base, base, [-0.01], accepted=True)


def test_budget_policies_report_exact_source_spans():
    text = "甲乙丙丁戊。甲。"

    def offsets(value):
        return [(i, i + 1) for i in range(len(value))]

    ranked = (Chunk(0, 6), Chunk(6, 8))
    assert load_context(text, ranked, offsets, 3, "prefix") == (Chunk(0, 3),)
    assert load_context(text, ranked, offsets, 3, "skip") == (Chunk(6, 8),)
    assert load_context(text, ranked, offsets, 3, "sentence") == (Chunk(6, 8),)


def test_byte_layout_proof_cannot_remove_conditions_or_create_markdown():
    src = "适合三类人群：已登记居民；须有证明的访客；仅负责复核的值班员。"
    after = "适合三类人群：\n\n已登记居民；\n\n须有证明的访客；\n\n仅负责复核的值班员。"
    assert proven_layout(src.encode(), after.encode())
    assert not proven_layout(src.encode(), after.replace("仅", "").encode())
    assert not proven_layout(src.encode(), after.replace("已登记", "未登记").encode())
    assert not proven_layout(src.encode(), after.replace("须有", "## 须有").encode())
    assert not proven_layout(("```\n\n" + src).encode(), ("```\n\n" + after).encode())
