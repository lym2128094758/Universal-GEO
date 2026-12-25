"""Compare adjacent accepted steps without moving the original reference set."""

from math import isfinite
from statistics import fmean

PROXIES = ("quality", "query", "extractability", "completeness", "budget_coverage")
QUERY_METRICS = ("query", "extractability", "budget_coverage")


def _known(x):
    return type(x) in (float, int) and 0 <= x <= 1 and isfinite(x)


def _index(reward):
    result = {}
    for row in reward.get("by_query") or []:
        q = row.get("query")
        if isinstance(q, str) and q.strip():
            # An ambiguous historical observation is ineligible for pairing.
            result[q] = None if q in result else row
    return result


def adjacent(queries, current, previous=None):
    """An absent previous argument denotes the first round, never a missing result."""
    first = previous is None
    left = _index(current if first else previous)
    right = _index(current)
    rows = []
    for q in dict.fromkeys(queries):
        a = left.get(q) or {}
        b = right.get(q) or {}
        changes = {}
        for key in PROXIES:
            ref = b.get("base", {}).get(key)
            prior_ref = a.get("base", {}).get(key)
            before = a.get("base" if first else "current", {}).get(key)
            after = b.get("current", {}).get(key)
            changes[key] = (
                after - before
                if all(map(_known, (ref, prior_ref, before, after)))
                and ref == prior_ref
                else None
            )
        specific = [changes[k] for k in QUERY_METRICS if changes[k] is not None]
        rows.append(
            {
                "query": q,
                "delta": changes,
                "query_gain": fmean(specific) if specific else None,
                "query_dimensions": len(specific),
            }
        )
    means = {}
    counts = {}
    for k in PROXIES:
        paired = [r["delta"][k] for r in rows if r["delta"][k] is not None]
        means[k] = fmean(paired) if paired else None
        counts[k] = len(paired)
    known = [x for x in means.values() if x is not None]
    return {
        "reference": "ORIGINAL" if first else "PREVIOUS_ACCEPTABLE",
        "delta": means,
        "paired": counts,
        "total_queries": len(rows),
        "by_query": rows,
        "local_gain": fmean(known) if known else None,
        "budget_steps": 1,
        "actual_cost": None,
        "business": None,
        "evidence": "LOCAL_PROXY",
    }


def with_steps(run):
    """Project old records at read time without rewriting the stored experiment."""
    previous = None
    steps = []
    for step in run["rounds"]:
        reward = step.get("reward") or {}
        if "step_change" not in step:
            change = adjacent(run.get("queries", []), reward, previous)
            step = {**step, "step_change": change}
        steps.append(step)
        previous = reward
    return {**run, "rounds": steps}
