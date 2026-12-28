"""Research decisions on fixed, verified variants. All scores are retrieval proxies."""

from math import ceil
from statistics import mean, pstdev


def vector(r):
    g = r["scores"]
    coverage = [x["coverage"] for m in r["search"] for x in m["engines"]]
    variation = [pstdev(x["score"] for x in m["engines"]) for m in r["search"]]
    uncertainty = mean(variation)
    return {
        "core": g[0],
        "secondary": mean(g[1:]) if len(g) > 1 else None,
        "average": mean(g),
        "worst": min(g),
        "coverage": mean(coverage),
        "stability": 1 - uncertainty,
        "cost": r["cost"],
        "reading_load": len(r["text"]) / max(1, r["text"].count("。")),
        "risk": r["risk"],
        "uncertainty": uncertainty,
    }


def decide(result):
    rows = [
        r
        for r in result["candidates"]
        if r["eligible"]
        and r["wp13"]
        and r["gate"] == "PASS"
        and r["proof"]["state"] == "AUTO_PASS"
    ]
    if not rows or rows[0]["id"] != "noop":
        raise ValueError("no safe fallback")
    vals = {r["id"]: vector(r) for r in rows}
    if len(vals) != len(rows):
        raise ValueError("duplicate candidate")

    def dominated(r):
        def objectives(x):
            return (*x["scores"], -x["cost"])

        for a in rows:
            pairs = list(zip(objectives(a), objectives(r), strict=True))
            if all(u >= v for u, v in pairs) and any(u > v for u, v in pairs):
                return True
        return False

    front = [r["id"] for r in rows if not dominated(r)]

    def metric(r, kind):
        g = r["scores"]
        v = vals[r["id"]]
        m = mean(g)
        # Worst expectation for a total-variation ball of radius 0.20 on query weights.
        remaining = 0.20
        robust = m
        for a in sorted(g, reverse=True):
            mass = min(1 / len(g), remaining)
            robust -= mass * (a - min(g))
            remaining -= mass
            if remaining <= 0:
                break
        return {
            "mean": (m,),
            "worst": (min(g), m),
            "pareto": (int(r["id"] in front), m),
            "constrained": (int(min(g) >= 0), m),
            "lcb": (m - 1.645 * v["uncertainty"],),
            "cvar": (mean(sorted(g)[: ceil(len(g) * 0.4)]), m),
            "dro": (robust,),
            "lexicographic": (min(g), g[0], m, v["coverage"]),
        }[kind] + (-r["cost"],)

    winners = {
        k: max(rows, key=lambda r: metric(r, k))["id"]
        for k in (
            "mean",
            "worst",
            "pareto",
            "constrained",
            "lcb",
            "cvar",
            "dro",
            "lexicographic",
        )
    }
    return {
        "vectors": vals,
        "front": front,
        "winners": winners,
        "authorized_for_save": False,
    }
