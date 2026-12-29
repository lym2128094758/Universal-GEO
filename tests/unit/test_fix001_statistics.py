from pathlib import Path

from scripts.fix001_recount import summaries, table
from scripts.fix001_statistics import exact, power

HUB = Path("research/review/engine-v4-fix001")


def test_pairing_and_primary():
    assert summaries(HUB)[:2] == (11063, 320)
    p = next(
        r
        for r in table(HUB / "fix09-effects.csv")
        if (r["cohort"], r["role"], r["arm"], r["metric"])
        == ("natural", "0", "B1", "adopted")
    )
    assert [int(p[k]) for k in ("n", "left", "right", "wins", "losses", "ties")] == [
        200,
        20,
        35,
        6,
        21,
        173,
    ]
    assert abs(exact(6, 21) - float(p["p"])) < 1e-12
    assert power(200, 34 / 260, 0.074) >= 0.8
