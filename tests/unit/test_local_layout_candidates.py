import pytest

from geo.generation.local_layout_candidates import evaluate_candidate, variants

SOURCE = (
    "本地控制系统采用有线网络连接各控制设备，主控制台提供独立连接状态。"
    "电源模块记录端口工作状态，操作人员可在监控界面查看每个端口。"
    "如果设备已经注销，则本操作不适用。"
)
SAFE = SOURCE.split("如果")[0]


def test_layout_edits_preserve_every_source_character_and_verify():
    candidate = next(iter(variants(SAFE, fmt="text")))
    result = evaluate_candidate(SAFE, candidate)
    assert result["verdict"] == "PASS"
    assert result["candidate"].replace("\n\n", "") == SAFE
    assert not list(
        variants(SAFE, fmt="text", frozen=[(candidate.start - 1, candidate.end + 1)])
    )
    assert not list(variants(SOURCE, fmt="text"))
    with pytest.raises(ValueError, match="version"):
        evaluate_candidate(SAFE + "增加", candidate)
