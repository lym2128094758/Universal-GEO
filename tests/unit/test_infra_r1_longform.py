import json

from geo.benchmark.longform import LIMITS, ROOT, dataset


def test_frozen_corpus_sizes_and_hash():
    manifest, rows = dataset()
    lock = json.loads((ROOT / "longform_v1.lock.json").read_text(encoding="utf-8"))
    lock["sha256"] = "".join(lock.pop("sha256_words"))
    assert manifest == lock
    assert len({row["family_id"] for row in rows}) == 30
    assert len({row["industry"] for row in rows}) == 6
    assert sum(len(row["queries"]) for row in rows) == 150
    for row in rows:
        low, high = LIMITS[row["tier"] - 1]
        assert low <= len(row["article"].strip()) <= high
        assert len(set(row["article"].split("\n\n"))) == len(
            row["article"].split("\n\n")
        )
