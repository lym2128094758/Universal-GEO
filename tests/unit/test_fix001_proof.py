import csv
from pathlib import Path

import pytest

from geo.build_strategy import fingerprint
from geo.studio.engine_v4_oava import render_oava
from geo.studio.fix001_eligibility import Scope
from geo.studio.fix001_proof import inspect

T = "蓝湾设备在常温模式下功率为300瓦。青枝服务台位于北馆二楼。"
Q = ["蓝湾设备在常温模式下功率是多少瓦？"]
R = [(0, T.index("。") + 1)]
V = render_oava(T, "E06", R, Q[0])


@pytest.mark.parametrize(
    "op,ranges,targets,v",
    [
        ("qa", R, Q, V.replace("300", "200")),
        ("lead", R, [], V),
        ("fake", R, Q, V),
        ("joint", R, Q, V),
        ("E06", R, ["其他问题？"], V),
        ("E06", [(0, 5)], Q, V),
        ("noop", [], [], V),
        ("seam", [], [], V),
    ],
)
def test_tamper(op, ranges, targets, v):
    x = inspect(
        T,
        Q,
        op,
        ranges,
        targets,
        v,
        Scope(fingerprint(T), True, True, True),
        anchors=[T[: R[0][1]]],
    )
    assert not x["eligible"] and x["qualification"]["level"] < 2


def test_no_approval_by_replay():
    z = inspect(
        T,
        Q,
        "E06",
        R,
        Q,
        V,
        Scope(fingerprint(T), True, True, True),
        anchors=[T[: R[0][1]]],
    )
    assert not z["eligible"] and "UNRESOLVED_BINDING" in z["proof"]["reasons"]


def test_replay_table():
    p = (
        Path(__file__).resolve().parents[2]
        / "research/review/engine-v4-fix001/fix03-replay.csv"
    )
    with p.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len({(r["family"], r["idx"]) for r in rows}) == 2253
    proved = [r for r in rows if r["old_proof"] == "1"]
    assert len(proved) == 643 and sum(r["level"] == "3" for r in proved) == 13
    assert all(r["production"] == "0" for r in rows)
