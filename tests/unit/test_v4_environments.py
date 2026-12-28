import csv
from collections import Counter
from pathlib import Path
from statistics import mean

import pytest

from scripts.v4_environments import Setting, chunks, context, grid, instruction

ROOT = Path(__file__).resolve().parents[2] / "research/review/engine-v4"


def table(name):
    with (ROOT / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def test_environment_counts_and_visibility():
    modes = grid()
    rows = table("v4-environments")
    grouped = Counter((r["mode"], r["arm"]) for r in rows)
    assert len(rows) == len({(r["mode"], r["arm"], r["family"]) for r in rows}) == 2484
    assert len(grouped) == 69 and set(grouped.values()) == {36}
    for r in rows:
        assert 0 <= int(r["used"]) <= modes[r["mode"]].budget
        assert bool(r["position"]) == bool(int(r["hit"]))
        if r["mode"] == "limit_one":
            assert int(r["target_blocks"]) <= 1
        if r["mode"] == "single":
            assert int(r["sources"]) <= 1
    for r in table("v4-environment-means"):
        g = [x for x in rows if (r["mode"], r["arm"]) == (x["mode"], x["arm"])]
        assert mean(int(x["hit"]) for x in g) == pytest.approx(float(r["hit"]))


def test_stride_boundaries_and_controls():
    fixture = "甲乙丙丁戊己庚辛壬癸"
    assert list(
        chunks(fixture, Setting(chunker="stride", width=4, overlap=2)).values()
    ) == [fixture[i : i + 4] for i in (0, 2, 4, 6)]
    with pytest.raises(ValueError):
        Setting(width=3, overlap=3)
    with pytest.raises(ValueError):
        Setting(budget=0)
    with pytest.raises(ValueError):
        Setting(order="gold-first")
    pool = {"T0": "甲面板", "T1": "甲面板", "T2": "乙面板", "C0": "丙面板"}

    def pack(**kwargs):
        return context(Setting(engine="GE-01", **kwargs), "甲", pool, {})

    assert len(pack()["parts"]) == 3 and len(pack(unique=False)["parts"]) == 4
    assert next(iter(pack(order="reverse")["roles"].values())) == "C0"
    assert len(pack(source_limit=1)["parts"]) == 2 and len(pack(top=1)["parts"]) == 1
    assert int(pack(penalty=3)["used"]) > 0


def test_rerank_uses_existing_dense_order_only():
    docs = {"T1": "面板数据", "C0": "粉笔书写"}
    dense = {"GE-04": ["T1", "C0"], "rrf_only": ["C0", "T1"]}
    assert (
        context(Setting(engine="GE-04"), "面板数据", docs, dense)["roles"]["1"] == "T1"
    )
    assert (
        context(Setting(engine="GE-04", rerank=0), "面板数据", docs, dense)["roles"][
            "1"
        ]
        == "C0"
    )
    with pytest.raises(ValueError):
        context(Setting(engine="GE-03"), "甲", docs, {"GE-03": ["missing"]})


def test_prompt_never_sees_gold():
    s = grid()["citation_full"]
    snap = {"parts": {"1": "问题材料"}}
    ref = {"query": "问题", "answers": ["禁用答案"], "fact": "私有金标"}
    output = instruction(ref, snap, s)
    assert "私有金标" not in output and "禁用答案" not in output and "完整句" in output
    assert output != instruction(ref, snap, Setting())
