"""Fictional test identities for the bidirectional regression check."""

import pytest

from scripts import geo007_acceptance as a


@pytest.fixture
def cases():
    return [("tests.unit.test_example", str(n)) for n in range(a.N)]


def test_same_names_regrouped_and_reordered(cases):
    old = [cases[:2430], cases[2430:2431], cases[2431:]]
    now = [cases[1:][::-1], cases[:1]]
    result = a.coverage(old, now, [("tests.unit.test_geo007_demo", "test_x")])
    assert result == {
        "previous": 2575,
        "current_baseline": 2575,
        "missing": 0,
        "unexpected": 0,
    }


@pytest.mark.parametrize(
    "defect",
    [
        "omitted",
        "duplicate",
        "renamed",
        "overlap",
        "same_size",
        "unrelated",
        "empty",
        "old_overlaps",
    ],
)
def test_fail_closed(cases, defect):
    old = [cases]
    now = [cases.copy()]
    new = [("tests.unit.test_geo007_demo", "test_y")]
    if defect == "omitted":
        now[0].pop()
    elif defect == "duplicate":
        now.append(cases[:1])
    elif defect == "renamed":
        now[0][0] = ("tests.unit.test_other", "0")
    elif defect == "overlap":
        new.extend(cases[-1:])
    elif defect == "same_size":
        now[0][1] = now[0][2]
    elif defect == "unrelated":
        new = [("tests.unit.test_example", "unrelated")]
    elif defect == "old_overlaps":
        old.append(cases[30:31])
    else:
        new = []
    with pytest.raises(ValueError):
        a.coverage(old, now, new)


def test_unsealed_collection_cannot_back_an_acceptance_claim(tmp_path):
    (tmp_path / "selection.json").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="private lock"):
        a.manifest(tmp_path)
