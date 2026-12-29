"""Frozen policies over the same safe, distinct candidates. Never read evaluation labels."""

from statistics import mean, pstdev

from geo.studio.engine_v4_decision import decide
from geo.studio.v4_reward import predict


def select(preview):
    rows = []
    seen = set()
    for r in preview["candidates"]:
        if r["id"] != "noop" and not (
            r["eligible"]
            and r["qualification"]["recommend"]
            and r["wp13"]
            and r["gate"] == "PASS"
            and r["proof"]["state"] == "AUTO_PASS"
        ):
            continue
        if r["text"] not in seen:
            seen.add(r["text"])
            rows.append(r)
    if not rows or rows[0]["id"] != "noop":
        raise ValueError("no original")
    if len({x["id"] for x in rows}) != len(rows):
        raise ValueError("duplicate id")
    if not rows[0]["eligible"]:
        return {k: "noop" for k in LABELS}, {}
    old = decide({"candidates": rows})

    def best(metric, allowed=lambda r: True):
        return max(
            (r for r in rows if allowed(r)),
            key=lambda x: (metric(x), -x["cost"]),
            default=rows[0],
        )["id"]

    def avg(r):
        return mean(r["scores"])

    def worst(r):
        return min(r["scores"])

    def env(r):
        return [
            mean(
                y["engines"][i]["score"] - b["engines"][i]["score"]
                for y, b in zip(r["search"], rows[0]["search"], strict=True)
            )
            for i in (0, 1)
        ]

    def lcb(r):
        e = env(r)
        return min(avg(r) - 1.645 * pstdev(e), avg(r) - 1.645 * pstdev(r["scores"]))

    pred = {
        r["id"]: predict(
            preview["original"],
            preview["questions"],
            r["text"],
            "A0" if r["id"] == "noop" else r["operation"],
        )
        for r in rows
    }
    chosen = {
        "B0": "noop",
        "common_fixed": next((r["id"] for r in rows if r["id"] == "E06"), "noop"),
        "B2": best(lambda r: (not r["substantive"], -r["cost"], avg(r))),
        "B3": next((r["id"] for r in rows if avg(r) > 0 and worst(r) >= 0), "noop"),
        "B4": best(avg),
        "B5": best(lambda r: (worst(r), avg(r))),
        "B6": best(lambda r: (avg(r), -max(1, len(r["ranges"]))), lambda r: avg(r) > 0),
        "B7": old["winners"]["constrained"],
        "B8": best(
            lambda r: (avg(r), worst(r)),
            lambda r: worst(r) >= 0 and min(env(r)) >= -0.01,
        ),
        "B9": best(
            lambda r: pred[r["id"]]["rank"],
            lambda r: pred[r["id"]]["state"] == "SHADOW",
        ),
        "B10": old["winners"]["pareto"],
        "B11": best(lcb),
        "primary": best(avg, lambda r: r["scores"][0] >= 0),
        "tolerant": best(avg, lambda r: worst(r) >= -0.01),
        "net": best(lambda r: avg(r) - 0.02 * r["cost"]),
        "risk": best(lambda r: avg(r) + min(0, worst(r)) - 0.02 * r["cost"]),
        "robust": best(lambda r: (min(env(r)), avg(r))),
    }
    return chosen, pred


LABELS = (
    "B0",
    "common_fixed",
    "B2",
    "B3",
    "B4",
    "B5",
    "B6",
    "B7",
    "B8",
    "B9",
    "B10",
    "B11",
    "primary",
    "tolerant",
    "net",
    "risk",
    "robust",
)


def oracle(rows):
    """Post-scoring only. Cannot supply a production choice or a body."""

    def ceiling(items):
        return max((int(r["adopted"]) for r in items), default=None)

    orig = next(r for r in rows if r["arm"] == "B0")
    chosen = next(r for r in rows if r["arm"] == "B8")
    ref = next(r for r in rows if r["arm"] == "B1")
    safe = ceiling(r for r in rows if int(r["recommendable"]))
    return {
        "measured_upper": ceiling(rows),
        "safe_upper": safe,
        "actual": int(chosen["adopted"]),
        "vs_original": int(chosen["adopted"]) - int(orig["adopted"]),
        "vs_fixed": int(chosen["adopted"]) - int(ref["adopted"]),
        "regret": safe - int(chosen["adopted"]) if safe is not None else None,
    }
