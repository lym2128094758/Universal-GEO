from collections import Counter

import pytest

from geo.build_strategy import fingerprint
from geo.studio.bt2_assembly import assemble
from geo.studio.bt2_components import diagnostics
from geo.studio.engine_v3_guard import spans
from geo.studio.fix001_eligibility import Scope
from scripts.bt2_components import audit


def test_all_templates_and_components(tmp_path):
    audit(tmp_path)
    import csv

    with (tmp_path / "components.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len({r["component"] for r in rows}) == 12
    assert set("ABCDEFGHIJ") <= {r["template"] for r in rows}
    assert Counter(r["level"] for r in rows)["3"] == 10


def test_incorrect_grant_and_ambiguous_identity():
    t = "青湾门票价格为90元。北陵书馆位于中心广场。"
    q = ["青湾门票价格是多少元？", "北陵书馆在哪里？"]
    _, _, ed = diagnostics(t, q, "test", spans(t))
    key = ed[0]["id"]
    with pytest.raises(PermissionError):
        assemble(t, q, [key], Scope("old", True, True, True), spans(t))
    with pytest.raises(KeyError):
        assemble(t, q, [key], Scope(fingerprint(t), True, True, True), [])
    z = assemble(t, q, [key], Scope(fingerprint(t), True, True, True, True), spans(t))
    assert z["qualification"]["level"] < 3
    assert z["restored"]


def test_second_step_keeps_blocking():
    t = "青湾门票价格为90元。北陵书馆位于中心广场。"
    q = ["北陵书馆在哪里？", "青湾门票价格是多少元？"]
    _, _, ed = diagnostics(t, q, "test", spans(t))
    qa = [r for r in ed if r["mode"] == "qa" and r["template"] in ("A", "E")]
    if len(qa) > 1 and qa[0]["ranges"] != qa[-1]["ranges"]:
        x = assemble(
            t,
            q,
            [qa[0]["id"], qa[-1]["id"]],
            Scope(fingerprint(t), True, True, True),
            spans(t),
        )
        assert x["restored"] and x["qualification"]["level"] < 3
    else:
        pytest.fail("test fixture does not exercise distinct questions")
