import pytest

from scripts.review001_verify import ARMS, IDS, VIEWS, checked, exact, paired


def rows():
    return [
        {
            "id": k,
            "arm": a,
            "view": v,
            "method": "ORIGINAL" if a == "PICK" else a,
            "state": "UNCHANGED",
            "reply": "complete",
            "observed": "1",
            "correct": "0",
            "strict": "0",
            "cited": "0",
            "abstained": "1",
            "wrong_source": "0",
            "unsupported": "0",
            "generated": "0",
            "changed": "0",
            "review": "0",
            "technical": "0",
            "alerts": "",
            "tokens": "0",
            "generation": "identity",
            "used": "256",
        }
        for k in IDS
        for a in ARMS
        for v in VIEWS
    ]


def test_intervals_and_recount():
    src = rows()
    by = checked(src)
    for k in IDS[:6]:
        by[k, "ORIGINAL", "preview"]["strict"] = "1"
    r = paired(by, "ORIGINAL")
    assert r["ci"][0] < r["delta"] < r["ci"][1]
    assert exact(0, 6) == 0.03125 and exact(0, 0) == 1


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("observed", "0"),
        ("strict", "1"),
        ("review", "1"),
        ("id", "R002"),
        ("method", "MOVE"),
        ("technical", "1"),
        ("changed", "1"),
        ("tokens", "-1"),
        ("reply", "invalid"),
    ],
)
def test_reject_corrupt_cell(field, bad):
    src = rows()
    src[0][field] = bad
    with pytest.raises(ValueError):
        checked(src)


def test_missing_and_incoherent_selection():
    src = rows()
    with pytest.raises(ValueError):
        checked(src[:-1])
    src[-1]["method"] = "MOVE"
    with pytest.raises(ValueError, match="selection"):
        checked(src)
