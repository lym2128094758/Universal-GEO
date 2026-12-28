"""Offline score contract, leakage checks and published denominators."""

import csv
import hashlib
import json
import math
from pathlib import Path

import pytest

from geo.studio import v4_reward as reward

ROOT = Path(__file__).resolve().parents[2] / "research/review/engine-v4"
TEXT = "甲型仪器的额定功率为30瓦。仅限室内使用。"
QS = ["额定功率是多少？", "能在什么环境使用？"]


def weights(tmp_path, **updates):
    n = len(reward.COLUMNS)
    m = {
        "features": reward.COLUMNS,
        "version": reward.VERSION,
        "state": "SHADOW",
        "mean": [0] * n,
        "scale": [1] * n,
        **{k: [0] * (n + 1) for k in reward.TERMS},
        **updates,
    }
    file = tmp_path / "test.json"
    file.write_text(json.dumps(m), encoding="utf8")
    return {"path": file, "digest": hashlib.sha256(file.read_bytes()).hexdigest()}


def test_shadow_moments_and_original(tmp_path):
    args = weights(tmp_path)
    z = reward.predict(TEXT, QS, TEXT + "\n\n" + TEXT, "A3", **args)
    assert z["p_change"] == z["p_positive_given_change"] == 0.5
    assert z["expected_gain"] == z["rank"] == 0
    assert z["uncertainty"] == pytest.approx(math.sqrt(0.3125))
    assert z["shadow"] and not z["authorized_for_save"]
    z = reward.predict(TEXT, QS, TEXT, "A0", **args)
    assert (
        z["p_change"] == z["uncertainty"] == 0 and z["p_positive_given_change"] is None
    )


@pytest.mark.parametrize(
    "why",
    [
        "empty",
        "unseen",
        "digest",
        "gone",
        "changed",
        "queries",
        "negative",
        "nan",
        "schema",
        "missing",
    ],
)
def test_abstention(tmp_path, why):
    args = weights(
        tmp_path,
        **(
            {"scale": [-1] * 20}
            if why == "negative"
            else {"change": [math.nan] * 21}
            if why == "nan"
            else {"state": "LIVE"}
            if why == "schema"
            else {}
        ),
    )
    if why == "digest":
        args["digest"] = "0" * 64
    if why == "gone":
        (tmp_path / "REVOKED").touch()
    if why == "missing":
        args["path"] = ""
    z = reward.predict(
        "" if why == "empty" else TEXT,
        QS[:1] if why == "queries" else QS,
        TEXT * 2,
        {"unseen": "X", "changed": "A0"}.get(why, "lead"),
        **args,
    )
    assert (
        z["state"] == "ABSTAIN"
        and z["expected_gain"] is None
        and not z["authorized_for_save"]
    )


def test_history_categories():
    pytest.importorskip("numpy")
    from scripts.v4_history import classify

    assert classify("", 0, False) == ("missing", None)
    assert classify(1, None, True) == ("missing", None)
    for x, kind in [(0, "floor"), (1, "ceiling"), (0.2, "interior_tie")]:
        assert classify(x, x, False) == (kind, 0)
        assert classify(x, x, True) == ("identical", 0)
    assert classify(0, 0.5, False) == ("gain", 0.5)
    assert classify(1, 0.5, False) == ("loss", -0.5)
    with pytest.raises(ValueError):
        classify(0, 1, True)
    with pytest.raises(ValueError):
        classify(0, math.nan, False)


def test_group_split_and_calibration():
    pytest.importorskip("sklearn")
    from scripts.v4_hurdle import fit_hurdle, split_families

    a = split_families(range(120))
    assert a == split_families(list(range(120)) * 2)
    assert [list(a.values()).count(k) for k in ("train", "calibrate", "test")] == [
        72,
        18,
        30,
    ]
    r = {"family": "one", "split": "train", "y": 0, "arm": "A0"}
    with pytest.raises(ValueError, match="calibration leakage"):
        fit_hurdle([r], [r | {"split": "calibrate"}])
    with pytest.raises(ValueError, match="unfit labels"):
        fit_hurdle([r | {"y": None}])
    with pytest.raises(ValueError, match="unfit labels"):
        fit_hurdle([r | {"split": "test"}])


def test_recount_public_rows():
    def rows(name):
        with (ROOT / ("v4-" + name + ".csv")).open(
            encoding="utf-8-sig", newline=""
        ) as f:
            return list(csv.DictReader(f))

    a = next(r for r in rows("history") if r["pilot"] == "all")
    assert (
        sum(
            int(a[k])
            for k in [
                "identical",
                "ceiling",
                "floor",
                "interior_tie",
                "gain",
                "loss",
                "missing",
            ]
        )
        == int(a["n"])
        == 56610
    )
    test = [r for r in rows("predictions") if r["arm"] != "A0"]
    assert len(test) == 122
    for r in rows("errors"):
        errs = [abs(float(x[r["model"]]) - float(x["y"])) for x in test if x["y"]]
        assert len(errs) == int(r["n"]) == 98
        assert sum(errs) / len(errs) == pytest.approx(float(r["mae"]))
    for r in rows("ranking"):
        picks = [
            x
            for x in rows("picks")
            if x["policy"] == r["policy"] and x["complete"] == "1"
        ]
        assert len(picks) == int(r["complete"]) == 20
        assert sum(float(x["net"]) for x in picks) / len(picks) == pytest.approx(
            float(r["observed_net"])
        )
        assert not r["danger_rate"] and not r["commercial_net"]
