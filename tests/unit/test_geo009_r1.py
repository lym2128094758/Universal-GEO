"""No private inputs or model calls."""

import shutil

import pytest

from scripts import geo009_generate as gen
from scripts import geo009_pairs as pairs
from scripts import geo009_run as run
from scripts import geo009_score as score
from scripts import geo009_train as train
from scripts import geo009_verify as verify
from scripts.geo009_reproduce import replay


def test_replay():
    replay()


@pytest.mark.parametrize(
    ("file", "before", "after"),
    [
        ("oof", "R090,1,R035", "R090,1,R090"),
        ("ledger", "complete,1", "reserved,1"),
        ("marker_audit", "LABEL,1,0", "LABEL,1,1"),
        ("pairs", "A,H,R090,1", "A,H,R090,2"),
    ],
)
def test_corruption(tmp_path, file, before, after):
    for path in verify.ROOT.iterdir():
        if path.suffix in (".csv", ".json"):
            shutil.copyfile(path, tmp_path / path.name)
    f = tmp_path / (file + ".csv")
    text = f.read_text(encoding="utf8")
    assert before in text
    f.write_text(text.replace(before, after, 1), encoding="utf8")
    with pytest.raises(ValueError):
        verify.verify(tmp_path)


def test_scope():
    s = "青山镇位于虚构地区，过去未曾改名。"
    drafts = gen.generate(s)
    assert set(drafts) == {"H", "E"}
    for op, t in drafts.items():
        assert run.prove(s, t, op)
        assert not run.prove(s, t.replace("未曾", "已"), op)
        assert not run.prove(s, s, op)
    assert not gen.generate("该地区是虚构示例。")
    assert not run.prove(
        "青山镇，过去没有记录。", "【青山镇】\n青山镇，过去没有记录。", "H"
    )


def test_first_query_only(monkeypatch):
    seen = []

    def capture(s, qs):
        seen.extend(qs)
        return None, {"E06": {"text": s}}

    monkeypatch.setattr(run, "arms", capture)
    assert run.fixed("虚构资料", "首问") == (None, ["E06_NO_SLOT"])
    assert seen == ["首问"]


def test_zero_and_multiple():
    parsed, n = score.metrics("【来源1】")
    assert n == 0 and parsed[1]["word_share"] == 0
    assert score.metrics("无引。")[0][1]["citation_share"] == 0
    parsed, _ = score.metrics("甲【来源1】【来源1】【来源2】。乙。")
    assert parsed[1]["citation_share"] == pytest.approx(2 / 3)
    assert parsed[1]["word_share"] == 0.25


@pytest.mark.parametrize(
    ("src", "strict", "alt"),
    [("【来源2】", 1, 1), ("资料2", 0, 1), ("2", 0, 1), ("1", 0, 0), ("猜2", 0, 0)],
)
def test_binding(src, strict, alt):
    j = {"parts": {"1": "甲地", "2": "甲地"}, "target": ["2"]}
    r = {
        "status": "complete",
        "parsed": {"answer": "甲地", "quote": "甲地", "source": src},
    }

    def oracle(t, _):
        return score.metrics(t)[0]

    assert score.score(j, r, ["甲地"], oracle)["strict"] == strict
    assert score.sensitivity(j, r, ["甲地"], oracle)["id_strict"] == alt
    j["parts"]["2"] = "**甲**地"
    assert not score.sensitivity(j, r, ["甲地"], oracle)["id_strict"]
    assert score.score(j, {"status": "missing"}, [], oracle)["strict"] == "UNKNOWN"


def test_training_and_null():
    assert train.predict([[1], [2]], [1, 1], [[3]]) == ("MEAN_ONLY", [1.0])
    assert train.predict([[1], [2]], [0, 1], [[3]])[0] == "L2"
    assert pairs.effects([])["pp"] == "UNKNOWN"
    assert pairs.effects([0, -0.5])["pp"] == -25
    with pytest.raises(ValueError):
        pairs.index([{"k": 1}] * 2, ["k"])
