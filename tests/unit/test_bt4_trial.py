from pathlib import Path

from scripts.bt4_recount import verify


def test_live_public_counts():
    report = verify(Path("research/review/core-breakthrough004"))
    assert report["unique_requests"] == 81 and report["valid"] == 42
    assert report["raw"]["G02"]["paired"] == 8
    assert report["raw"]["G07"]["losses"] == 1
